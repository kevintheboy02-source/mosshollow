import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { Reflector } from "three/examples/jsm/objects/Reflector.js";
import { staticFile } from "../assets";
import { applyMosshollowLook, MH_LOOK } from "./mats";

/** World pieces exported by blender/mosshollow_world.py; all share one diorama frame at the origin. */
/** Set ink: the look-dev scaling (refDist 3.2, floor 0.62) thins lines to ~1 px at 8-60 m, so the set keeps
 *  ~1.7 px in the wide and ~2.6 px within 12 m. Cast in set shots uses CAST_INK (a step heavier, hero > set). */
export const WORLD_INK = { refDist: 14, minS: 0.75, maxS: 1.15 };
export const CAST_INK = { refDist: 8, minS: 0.9, maxS: 1.3 };

export const WORLD_PIECES = ["Terrain", "TreeLine", "FallenLog", "LanternTower", "Burrow", "NoodleStall", "PostBoat"] as const;
export const WATER_Y = -0.15;
const PROPS = ["Lantern", "Teapot", "Barrel", "OilCan"] as const;

/** Dusk (0) -> night (1) palette. Lantern light is the story light: as the sky falls the ambient goes cool
 *  and dark (shadow floor and rim drop with it), and the lanterns, windows and stove carry the frame. */
const DUSK = {
  skyTop: "#4d3f86", horizon: "#f0a27a", glow: "#ffd09a", fog: "#b98f9b",
  hemiSky: "#f3c4ad", hemiGround: "#4c3c55", hemi: 0.85,
  key: "#ffb27a", keyPower: 1.55, fill: "#8fa6ff", fillPower: 0.5,
  lantern: 0.35, emissive: 0.85, water: ["#3e6f7d", "#24485e"], glint: "#3a2c30", stars: 0,
  cloudLit: "#ffd6b4", cloudShade: "#b9849c", cloud: 1, moon: 0,
  floor: [0.3, 0.3, 0.3], rim: 0.29, mist: 0.26,
};
// 2026-12-07 relight: brighter, more saturated moonlit blue (was hemi 0.32 / key 0.5 / floor .06 - read murky)
const NIGHT = {
  skyTop: "#0f1c4a", horizon: "#3a58a0", glow: "#5274c4", fog: "#2b4278",
  hemiSky: "#4d68c4", hemiGround: "#1b2050", hemi: 0.62,
  key: "#b0c4ff", keyPower: 0.85, fill: "#6f8cf0", fillPower: 0.42,
  lantern: 1.35, emissive: 2.4, water: ["#1f4a6e", "#10264a"], glint: "#2a3c6a", stars: 1,
  cloudLit: "#6a84c4", cloudShade: "#22305e", cloud: 0.85, moon: 1,
  floor: [0.12, 0.14, 0.24], rim: 0.16, mist: 0.2,
};
/** Night "lantern key" grade for medium and close shots: the frame is close enough that the door lantern
 *  must be the key, so ambient drops further and goes blue-violet, the toon shadow band opens so the lantern
 *  pool falls off, and the moon becomes a cool rim from behind. Blended by t, so dusk is untouched. */
const LANTERN_KEY = { // 2026-12-07 relight: ambient lifted (was hemi .14 / floor .028) so close shots are not black
  hemiSky: "#5a62c4", hemiGround: "#1a1a44", hemi: 0.4, keyPower: 0.6, fillPower: 0.26,
  band: 0.1, floor: [0.09, 0.1, 0.19], rim: 1.9, rimColor: [0.5, 0.68, 1.0],
  lantern: 0.75, lanternRange: 4.2, fog: "#1c2c5e",
};
/** Moon (night) / key light direction, placed in the upper left of the wide. */
const MOON_DIR = new THREE.Vector3(-0.133, 0.292, -0.947).normalize();

const mixColor = (a: string, b: string, t: number) => new THREE.Color(a).lerp(new THREE.Color(b), t);
const mix = (a: number, b: number, t: number) => a + (b - a) * t;

/** Seeded PRNG so every render of a frame is identical (determinism gate). */
const rng = (seed: number) => () => {
  seed = (seed * 16807) % 2147483647;
  return (seed - 1) / 2147483646;
};

const WaterShader = {
  name: "MosshollowToonWater",
  uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {
    color: { value: null },
    tDiffuse: { value: null },
    textureMatrix: { value: null },
    uShallow: { value: new THREE.Color() },
    uDeep: { value: new THREE.Color() },
    uReflect: { value: 0.42 },
    uTime: { value: 0 },
    uGlint: { value: new THREE.Color() },
  }]),
  vertexShader: /* glsl */ `
    uniform mat4 textureMatrix;
    varying vec4 vUvProj;
    varying vec3 vWorld;
    #include <fog_pars_vertex>
    void main() {
      vUvProj = textureMatrix * vec4(position, 1.0);
      vec4 w = modelMatrix * vec4(position, 1.0);
      vWorld = w.xyz;
      vec4 mvPosition = viewMatrix * w;
      gl_Position = projectionMatrix * mvPosition;
      #include <fog_vertex>
    }`,
  fragmentShader: /* glsl */ `
    uniform vec3 color;
    uniform sampler2D tDiffuse;
    uniform vec3 uShallow;
    uniform vec3 uDeep;
    uniform vec3 uGlint;
    uniform float uReflect;
    uniform float uTime;
    varying vec4 vUvProj;
    varying vec3 vWorld;
    #include <fog_pars_fragment>
    float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
    float vnoise(vec2 p) {
      vec2 i = floor(p), f = fract(p);
      f = f * f * (3.0 - 2.0 * f);
      return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
    }
    void main() {
      // Detail fades with distance so the far pond reads as a calm mirror, not a stripe pattern.
      float dist = length(vWorld.xz - cameraPosition.xz);
      float fade = 1.0 - smoothstep(14.0, 60.0, dist);
      // Irregular ripples (value noise, not sines) bend the mirror image a little.
      float n1 = vnoise(vec2(vWorld.x * 0.35, vWorld.z * 1.6) + uTime * 0.05);
      float n2 = vnoise(vec2(vWorld.x * 1.1 + 7.0, vWorld.z * 4.0) - uTime * 0.04);
      vec2 rip = (vec2(n1, n2) - 0.5) * 0.010 * (0.35 + 0.65 * fade);
      vec4 uv = vUvProj;
      uv.xy += rip * uv.w;
      vec3 refl = texture2DProj(tDiffuse, uv).rgb;
      float l = dot(refl, vec3(0.299, 0.587, 0.114));
      // Soft 4-step posterize: hard steps cut the smooth sky gradient into dark blobs near the camera.
      float s4 = l * 4.0;
      float q = (floor(s4) + smoothstep(0.3, 0.7, fract(s4))) / 4.0;
      refl *= mix(1.0, q / max(l, 1e-3), 0.65);
      float deep = clamp(vWorld.z / 30.0, 0.0, 1.0);
      vec3 c = mix(mix(uShallow, uDeep, deep), refl, uReflect);
      // Broken painted glint dashes: sparse, stretched along x, gated by a slow mask, gone in the distance.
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
    uTop: { value: new THREE.Color() },
    uHorizon: { value: new THREE.Color() },
    uGlow: { value: new THREE.Color() },
    uGlowDir: { value: new THREE.Vector3(-0.55, 0.12, -0.83).normalize() },
    uCloudLit: { value: new THREE.Color() },
    uCloudShade: { value: new THREE.Color() },
    uCloud: { value: 1 },
    uMoonDir: { value: MOON_DIR.clone() },
    uMoon: { value: 0 },
  },
  vertexShader: /* glsl */ `
    varying vec3 vDir;
    void main() {
      vDir = normalize(position);
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }`,
  fragmentShader: /* glsl */ `
    uniform vec3 uTop; uniform vec3 uHorizon; uniform vec3 uGlow; uniform vec3 uGlowDir;
    uniform vec3 uCloudLit; uniform vec3 uCloudShade; uniform float uCloud;
    uniform vec3 uMoonDir; uniform float uMoon;
    varying vec3 vDir;
    float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
    float vnoise(vec2 p) {
      vec2 i = floor(p), f = fract(p);
      f = f * f * (3.0 - 2.0 * f);
      return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
    }
    float fbm(vec2 p) {
      float s = 0.0, a = 0.5;
      for (int i = 0; i < 5; i++) { s += a * vnoise(p); p = p * 2.03 + vec2(1.7, 9.2); a *= 0.5; }
      return s;
    }
    void main() {
      vec3 d = normalize(vDir);
      float h = clamp(d.y, -0.1, 1.0);
      vec3 c = mix(uHorizon, uTop, smoothstep(0.0, 0.55, h));
      c += uGlow * pow(max(dot(d, uGlowDir), 0.0), 6.0) * 0.55;
      // Painted clouds: sky-plane fbm stretched along the horizon, cut into two flat tones with a lit rim
      // on the side facing the glow; kept to a band above the tree line.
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
      // Moon disc and a two-step halo.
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

export type MossWorld = {
  root: THREE.Group;
  /** Show or hide every FrontWall_* node (log room, burrow) for interior shots. */
  setFrontWalls(visible: boolean): void;
  /** Hide Terrain dressing whose centre lies inside the x/z box (cutaway camera paths); null restores it. */
  clearYard(box: { minX: number; maxX: number; minZ: number; maxZ: number } | null): void;
  /** 0 = dusk, 1 = night. */
  setTime(t: number, seconds?: number, opts?: { lanternKey?: boolean }): void;
  /** multiply the time-of-day emissives (market bulbs, boat lantern, stove...) by k after setTime; 0 = dark village */
  scaleGlow(k: number): void;
  /** Mist and fog follow the camera distance so close shots stay clear and wides read misty. */
  frameFog(cameraDistance: number): void;
  triangles(): number;
  /** World position of a staging empty exported with the set (Mark_* / Anchor_*), or null. */
  mark(name: string): THREE.Vector3 | null;
};

const loader = new GLTFLoader();
const load = (path: string) => loader.loadAsync(staticFile(`mosshollow/${path}`));

export async function buildWorld(scene: THREE.Scene, inkPx: number): Promise<MossWorld> {
  const [pieces, props] = await Promise.all([
    Promise.all(WORLD_PIECES.map((p) => load(`world/${p}.glb`))),
    Promise.all(PROPS.map((p) => load(`props/${p}.glb`))),
  ]);
  const propScenes = new Map(PROPS.map((p, i) => [p, props[i].scene] as const));
  const root = new THREE.Group();
  root.name = "Mosshollow";
  scene.add(root);

  const lanternSpots: Array<{ pos: THREE.Vector3; scale: number }> = [];
  for (const [i, gltf] of pieces.entries()) {
    const piece = gltf.scene;
    piece.name = WORLD_PIECES[i];
    const anchors: THREE.Object3D[] = [];
    piece.traverse((n) => {
      if (/^Anchor_/.test(n.name)) anchors.push(n);
      // Open ground has no back faces to draw an ink hull from.
      if (/Pond_shore_ground|Lily_pad/i.test(n.name)) n.userData.noInk = true;
    });
    applyMosshollowLook(piece, inkPx, WORLD_INK);
    for (const a of anchors) {
      const kind = a.name.split("_")[1] as (typeof PROPS)[number];
      const src = propScenes.get(kind);
      if (!src) continue;
      const prop = src.clone(true);
      applyMosshollowLook(prop, inkPx, WORLD_INK);
      a.add(prop);
    }
    root.add(piece);
  }
  root.updateMatrixWorld(true);
  root.traverse((n) => {
    if (/^Anchor_Lantern/.test(n.name)) {
      const pos = n.getWorldPosition(new THREE.Vector3());
      const s = n.getWorldScale(new THREE.Vector3()).x;
      pos.y += 0.42 * s;
      lanternSpots.push({ pos, scale: s });
    }
  });

  // Emissive materials (windows, paper lanterns, stove) scale with the time of day.
  const emissive: Array<{ mat: THREE.MeshToonMaterial; base: number; col: THREE.Color }> = [];
  const seen = new Set<THREE.Material>();
  root.traverse((n) => {
    const m = n as THREE.Mesh;
    if (!m.isMesh || m.userData.isInk) return;
    for (const mat of [m.material].flat() as THREE.MeshToonMaterial[]) {
      if (seen.has(mat) || !mat.emissiveMap) continue;
      seen.add(mat);
      emissive.push({ mat, base: mat.emissiveIntensity || 1, col: mat.color.clone() });
    }
  });

  // Lights: hemisphere + low key + cool fill + warm lantern points.
  const hemi = new THREE.HemisphereLight();
  const key = new THREE.DirectionalLight();
  key.position.set(-22, 15, 24);
  const keyDusk = key.position.clone();
  const fill = new THREE.DirectionalLight();
  fill.position.set(20, 7, 14);
  root.add(hemi, key, fill);
  const lanterns = lanternSpots.map(({ pos, scale }) => {
    const big = scale > 2;
    const l = new THREE.PointLight("#ffb35c", 1, big ? 32 : 5.5, 2);
    l.position.copy(pos);
    l.userData.power = big ? 90 : 7;
    l.userData.range = l.distance;
    root.add(l);
    return l;
  });

  // Sky dome, stars, fog, mist.
  const sky = new THREE.Mesh(new THREE.SphereGeometry(320, 32, 16), new THREE.ShaderMaterial({
    ...SkyShader, uniforms: THREE.UniformsUtils.clone(SkyShader.uniforms), side: THREE.BackSide, depthWrite: false, fog: false,
  }));
  sky.name = "Sky";
  sky.userData.noCount = true;
  root.add(sky);
  // Stars: many small and a few bright, above the tree line only.
  const rand = rng(7);
  const starSets = [{ n: 1600, size: 1.6 }, { n: 220, size: 2.8 }].map(({ n, size }) => {
    const pos: number[] = [];
    while (pos.length < n * 3) {
      const v = new THREE.Vector3(rand() * 2 - 1, rand() * 0.95 + 0.06, rand() * 2 - 1).normalize();
      if (v.y < 0.07) continue;
      v.multiplyScalar(300);
      pos.push(v.x, v.y, v.z);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    const mat = new THREE.PointsMaterial({ color: "#fff4dc", size, sizeAttenuation: false, transparent: true, fog: false, depthWrite: false });
    const pts = new THREE.Points(geo, mat);
    pts.userData.noCount = true;
    root.add(pts);
    return { pts, mat };
  });
  scene.fog = new THREE.Fog("#ffffff", 40, 160);

  // Layered low mist: over the water, behind the village, and between the trees.
  const mistTex = mistTexture();
  const mists: THREE.Sprite[] = [];
  const mr = rng(11);
  const layers = [
    { n: 24, x: 28, z: [2, 30], y: [0.2, 0.9], w: [10, 18], h: [1.3, 2.3], o: 1.0 },
    { n: 12, x: 30, z: [-13, -9], y: [0.8, 2.6], w: [12, 18], h: [2.2, 3.4], o: 0.9 },
    { n: 16, x: 36, z: [-27, -15], y: [1.5, 5.0], w: [14, 22], h: [3.0, 5.0], o: 1.15 },
  ];
  for (const L of layers) {
    for (let i = 0; i < L.n; i++) {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: mistTex, transparent: true, depthWrite: false, opacity: 0.25, fog: true }));
      s.position.set(-L.x + 2 * L.x * mr(), mix(L.y[0], L.y[1], mr()), mix(L.z[0], L.z[1], mr()));
      s.scale.set(mix(L.w[0], L.w[1], mr()), mix(L.h[0], L.h[1], mr()), 1);
      s.userData.noCount = true;
      s.userData.layerOpacity = L.o;
      s.renderOrder = 2;
      mists.push(s);
      root.add(s);
    }
  }

  const water = new Reflector(new THREE.PlaneGeometry(220, 150), {
    textureWidth: 540, textureHeight: 960, clipBias: 0.003, shader: WaterShader, multisample: 4,
  });
  water.name = "Pond_water";
  water.rotation.x = -Math.PI / 2;
  water.position.set(0, WATER_Y, 45);
  water.userData.noCount = true;
  (water.material as THREE.ShaderMaterial).fog = true;
  root.add(water);
  const wu = (water.material as THREE.ShaderMaterial).uniforms;

  const yard: Array<{ mesh: THREE.Mesh; c: THREE.Vector3 }> = [];
  root.getObjectByName("Terrain")?.traverse((n) => {
    const m = n as THREE.Mesh;
    if (!m.isMesh || m.userData.isInk || /Pond_shore_ground/i.test(m.name)) return;
    m.geometry.computeBoundingBox();
    yard.push({ mesh: m, c: m.geometry.boundingBox!.getCenter(new THREE.Vector3()).applyMatrix4(m.matrixWorld) });
  });

  let lanternKey = 0;
  const frontWalls: THREE.Object3D[] = [];
  root.traverse((n) => { if (/FrontWall/.test(n.name)) frontWalls.push(n); });

  return {
    root,
    setFrontWalls(visible) {
      for (const n of frontWalls) n.visible = visible;
    },
    clearYard(box) {
      for (const { mesh, c } of yard) {
        mesh.visible = !box || c.x < box.minX || c.x > box.maxX || c.z < box.minZ || c.z > box.maxZ;
      }
    },
    scaleGlow(k) { if (k >= 1) return; for (const e of emissive) { e.mat.emissiveIntensity *= 0.03 + 0.97 * k; e.mat.color.copy(e.col).multiplyScalar(0.3 + 0.7 * k); } for (const l of lanterns) if (l.userData.power < 50) l.intensity *= k; },
    setTime(t, seconds = 0, opts = {}) {
      const k = (lanternKey = opts.lanternKey ? t : 0);
      const su = (sky.material as THREE.ShaderMaterial).uniforms;
      su.uTop.value.copy(mixColor(DUSK.skyTop, NIGHT.skyTop, t));
      su.uHorizon.value.copy(mixColor(DUSK.horizon, NIGHT.horizon, t));
      su.uGlow.value.copy(mixColor(DUSK.glow, NIGHT.glow, t));
      su.uCloudLit.value.copy(mixColor(DUSK.cloudLit, NIGHT.cloudLit, t));
      su.uCloudShade.value.copy(mixColor(DUSK.cloudShade, NIGHT.cloudShade, t));
      su.uCloud.value = mix(DUSK.cloud, NIGHT.cloud, t);
      su.uMoon.value = mix(DUSK.moon, NIGHT.moon, t);
      for (const { pts, mat } of starSets) {
        mat.opacity = mix(DUSK.stars, NIGHT.stars, t);
        pts.visible = mat.opacity > 0.01;
      }
      const fogColor = mixColor(DUSK.fog, NIGHT.fog, t).lerp(new THREE.Color(LANTERN_KEY.fog), k);
      (scene.fog as THREE.Fog).color.copy(fogColor);
      const mistColor = fogColor.clone().lerp(new THREE.Color("#ffffff"), mix(0.25, 0.18, t));
      for (const s of mists) {
        s.material.color.copy(mistColor);
        s.material.opacity = mix(DUSK.mist, NIGHT.mist, t) * s.userData.layerOpacity;
      }
      hemi.color.copy(mixColor(DUSK.hemiSky, NIGHT.hemiSky, t).lerp(new THREE.Color(LANTERN_KEY.hemiSky), k));
      hemi.groundColor.copy(mixColor(DUSK.hemiGround, NIGHT.hemiGround, t).lerp(new THREE.Color(LANTERN_KEY.hemiGround), k));
      hemi.intensity = mix(mix(DUSK.hemi, NIGHT.hemi, t), LANTERN_KEY.hemi, k);
      key.color.copy(mixColor(DUSK.key, NIGHT.key, t));
      key.intensity = mix(mix(DUSK.keyPower, NIGHT.keyPower, t), LANTERN_KEY.keyPower, k);
      key.position.copy(keyDusk).lerp(MOON_DIR.clone().multiplyScalar(40), t);
      fill.color.copy(mixColor(DUSK.fill, NIGHT.fill, t));
      fill.intensity = mix(mix(DUSK.fillPower, NIGHT.fillPower, t), LANTERN_KEY.fillPower, k);
      // Linear values (the look-dev default is 0.3 grey), not sRGB hex.
      MH_LOOK.floor.value.setRGB(...(DUSK.floor.map((v, i) => mix(mix(v, NIGHT.floor[i], t), LANTERN_KEY.floor[i], k)) as [number, number, number]));
      MH_LOOK.rim.value = mix(mix(DUSK.rim, NIGHT.rim, t), LANTERN_KEY.rim, k);
      MH_LOOK.band.value = mix(96 / 255, LANTERN_KEY.band, k);
      MH_LOOK.rimColor.value.setRGB(...([1.0, 0.93, 0.79].map((v, i) => mix(v, LANTERN_KEY.rimColor[i], k)) as [number, number, number]));
      MH_LOOK.rimDir.value.copy(MOON_DIR).multiplyScalar(k);
      const lanternLevel = mix(mix(DUSK.lantern, NIGHT.lantern, t), LANTERN_KEY.lantern, k);
      for (const l of lanterns) {
        const big = l.userData.power > 50;
        l.intensity = l.userData.power * (big ? mix(DUSK.lantern, NIGHT.lantern, t) : lanternLevel);
        l.distance = big ? l.userData.range : mix(l.userData.range, LANTERN_KEY.lanternRange, k);
      }
      for (const e of emissive) { e.mat.emissiveIntensity = e.base * mix(DUSK.emissive, NIGHT.emissive, t); e.mat.color.copy(e.col); }
      wu.uShallow.value.copy(mixColor(DUSK.water[0], NIGHT.water[0], t));
      wu.uDeep.value.copy(mixColor(DUSK.water[1], NIGHT.water[1], t));
      wu.uGlint.value.copy(mixColor(DUSK.glint, NIGHT.glint, t));
      wu.uTime.value = seconds;
    },
    mark(name) {
      const o = root.getObjectByName(name);
      return o ? o.getWorldPosition(new THREE.Vector3()) : null;
    },
    frameFog(d) {
      const fog = scene.fog as THREE.Fog;
      // Lantern-key night shots sink the background into deep blue sooner.
      fog.near = d * mix(0.9, 0.7, lanternKey);
      fog.far = mix(d * 3.2 + 30, d * 2.4 + 16, lanternKey);
    },
    triangles() {
      let total = 0;
      root.traverse((n) => {
        const m = n as THREE.Mesh;
        if (!m.isMesh || m.userData.isInk || m.userData.noCount || !m.visible) return;
        const g = m.geometry;
        total += (g.index ? g.index.count : g.attributes.position.count) / 3;
      });
      return total;
    },
  };
}
