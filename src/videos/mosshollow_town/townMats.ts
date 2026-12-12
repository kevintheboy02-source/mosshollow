import * as THREE from "three";
import { hullGeometry, InkOpts, MH_LOOK, toonFromBaked } from "./mats";

/** Town-side material helpers. mats.ts stays untouched (shared with the cast); this file adds:
 *  - toon conversion for town GLBs exported without a bake (--nobake layout passes: flat colour, neutral mask),
 *  - an ink hull that also works on InstancedMesh (instanced kit props, trees, lanterns). */

let WHITE: THREE.DataTexture | null = null;
let MASK: THREE.DataTexture | null = null;
const tex1 = (r: number, g: number, b: number) => {
  const t = new THREE.DataTexture(new Uint8Array([r, g, b, 255]), 1, 1, THREE.RGBAFormat);
  t.needsUpdate = true;
  return t;
};

/** Baked GLB material -> the short's toon material; unbaked -> same shader with a white map + neutral mask
 *  (AO 1, no wear, wood ramp ID) so un-baked blockouts read in the same bands and grade. */
export function toonTown(src: THREE.MeshStandardMaterial): THREE.MeshToonMaterial {
  if (src.map && src.aoMap) return toonFromBaked(src);
  WHITE ??= tex1(255, 255, 255);
  MASK ??= tex1(255, 0, 170);
  const fake = src.clone() as THREE.MeshStandardMaterial;
  fake.map = WHITE;
  fake.aoMap = MASK;
  const m = toonFromBaked(fake);
  m.name = src.name;
  return m;
}

const INK_MATS = new Map<string, THREE.MeshBasicMaterial>();
/** Same screen-constant back-face hull as mats.ts inkMat, plus the instance rotation for InstancedMesh. */
export function townInkMat(o: InkOpts & { widthPx: number }) {
  const color = o.color ?? "#241726";
  const refDist = o.refDist ?? 3.2, minS = o.minS ?? 0.62, maxS = o.maxS ?? 1.12;
  const key = `${o.widthPx.toFixed(2)}_${color}_${refDist}_${minS}_${maxS}`;
  let m = INK_MATS.get(key);
  if (m) return m;
  m = new THREE.MeshBasicMaterial({ color: new THREE.Color(color), side: THREE.BackSide, fog: true,
    polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
  m.onBeforeCompile = (sh) => {
    sh.uniforms.uWidthPx = { value: o.widthPx };
    sh.uniforms.uRefDist = { value: refDist };
    sh.uniforms.uMinS = { value: minS };
    sh.uniforms.uMaxS = { value: maxS };
    sh.vertexShader = sh.vertexShader
      .replace("#include <common>", "#include <common>\nuniform float uWidthPx; uniform float uRefDist; uniform float uMinS; uniform float uMaxS;")
      .replace("#include <project_vertex>", `#include <project_vertex>
        {
          #ifdef USE_INSTANCING
            vec3 nV = normalize(normalMatrix * (mat3(instanceMatrix) * normal));
          #else
            vec3 nV = normalize(normalMatrix * normal);
          #endif
          vec2 clipN = (projectionMatrix * vec4(nV, 0.0)).xy;
          float lenN = length(clipN);
          float aspect = projectionMatrix[1][1] / projectionMatrix[0][0];
          vec2 dir = lenN > 1e-5 ? normalize(clipN * vec2(aspect, 1.0)) : vec2(0.0);
          float distS = clamp(uRefDist / max(gl_Position.w, 0.35), uMinS, uMaxS);
          gl_Position.xy += dir * (uWidthPx * distS) * vec2(2.0 / (1920.0 * aspect), 2.0 / 1920.0) * gl_Position.w;
          gl_Position.z += 0.00012 * gl_Position.w;
        }`);
  };
  m.customProgramCacheKey = () => `mosshollow_town_ink_${key}`;
  INK_MATS.set(key, m);
  return m;
}

/** Convert every material under root to the toon look and add ink hulls (skips userData.noInk meshes). */
export function applyTownLook(root: THREE.Object3D, ink: InkOpts & { widthPx: number }) {
  const converted = new Map<THREE.Material, THREE.MeshToonMaterial>();
  const convert = (src: THREE.Material) => {
    if ((src as THREE.MeshToonMaterial).isMeshToonMaterial) return src;
    let m = converted.get(src);
    if (!m) { m = toonTown(src as THREE.MeshStandardMaterial); converted.set(src, m); }
    return m;
  };
  const meshes: THREE.Mesh[] = [];
  root.traverse((n) => {
    const mesh = n as THREE.Mesh;
    if (!mesh.isMesh || mesh.userData.isInk) return;
    mesh.material = Array.isArray(mesh.material) ? mesh.material.map(convert) : convert(mesh.material);
    if (/glint|whisker|mouth.aperture/i.test(mesh.name)) mesh.userData.noInk = true;
    meshes.push(mesh);
  });
  const mat = townInkMat(ink);
  for (const m of meshes) {
    if (m.userData.noInk) continue;
    const hull = new THREE.Mesh(hullGeometry(m.geometry), mat);
    hull.userData.isInk = true;
    m.add(hull);
  }
  return root;
}

export { MH_LOOK };
