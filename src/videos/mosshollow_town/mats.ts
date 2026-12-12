import * as THREE from "three";
import { mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";
let RAMP: THREE.DataTexture | null = null;
/** 4 crisp toon bands: deep core shadow / cool shadow / half-tone / lit */
export const toonRamp = () => {
  if (RAMP) return RAMP;
  const d = new Uint8Array([
    96, 96, 96, 255,
    166, 166, 166, 255,
    224, 224, 224, 255,
    255, 255, 255, 255,
  ]);
  RAMP = new THREE.DataTexture(d, 4, 1, THREE.RGBAFormat);
  RAMP.minFilter = RAMP.magFilter = THREE.NearestFilter;
  RAMP.generateMipmaps = false;
  RAMP.needsUpdate = true;
  return RAMP;
};

/** Dark plum character silhouette ink (#201628-#2f1d28). */
export const INK = "#241726";
const INK_MATS = new Map<string, THREE.MeshBasicMaterial>();

export type InkOpts = {
  color?: string;
  widthPx?: number;
  refDist?: number;
  minS?: number;
  maxS?: number;
  fog?: boolean;
};

/** Screen-constant clip-space back-face hull extruded along smoothed normals (supports hierarchy: hero/prop/BG). */
export const inkMat = (w = 0.012, o: InkOpts = {}) => {
  const widthPx = o.widthPx ?? Math.max(1.0, Math.min(3.3, w * 245));
  const color = o.color ?? INK;
  const refDist = o.refDist ?? 3.2;
  const minS = o.minS ?? 0.62;
  const maxS = o.maxS ?? 1.12;
  const fog = o.fog ?? true;
  const key = `${widthPx.toFixed(2)}_${color}_${refDist.toFixed(1)}_${minS.toFixed(2)}_${maxS.toFixed(2)}_${fog ? 1 : 0}`;
  let m = INK_MATS.get(key);
  if (m) return m;

  m = new THREE.MeshBasicMaterial({
    color: new THREE.Color(color),
    side: THREE.BackSide,
    fog,
    polygonOffset: true,
    polygonOffsetFactor: 1,
    polygonOffsetUnits: 1,
  });
  m.onBeforeCompile = (sh) => {
    sh.uniforms.uWidthPx = { value: widthPx };
    sh.uniforms.uRefDist = { value: refDist };
    sh.uniforms.uMinS = { value: minS };
    sh.uniforms.uMaxS = { value: maxS };
    sh.vertexShader = sh.vertexShader
      .replace("#include <common>", "#include <common>\nuniform float uWidthPx; uniform float uRefDist; uniform float uMinS; uniform float uMaxS;")
      .replace(
        "#include <project_vertex>",
        `#include <project_vertex>
        {
          #if defined( USE_SKINNING ) || defined( USE_ENVMAP )
            vec3 nV = normalize(transformedNormal);
            #ifdef FLIP_SIDED
              nV = -nV;
            #endif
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
        }`
      );
  };
  m.customProgramCacheKey = () => `mosshollow_ink_${key}`;
  INK_MATS.set(key, m);
  return m;
};

const HULLS = new WeakMap<THREE.BufferGeometry, THREE.BufferGeometry>();
/** welded copy (positions + skin + morphs) with averaged normals, so UV/material seams don't tear the outline */
export const hullGeometry = (g: THREE.BufferGeometry) => {
  let h = HULLS.get(g);
  if (h) return h;
  const authored = g.getAttribute("_smoothnormal");
  if (authored) {
    h = g.clone();
    h.setAttribute("normal", authored);
    HULLS.set(g, h);
    return h;
  }
  const p = new THREE.BufferGeometry();
  p.setAttribute("position", g.getAttribute("position").clone());
  for (const a of ["skinIndex", "skinWeight"]) if (g.getAttribute(a)) p.setAttribute(a, g.getAttribute(a).clone());
  if (g.morphAttributes.position) p.morphAttributes.position = g.morphAttributes.position.map((x) => x.clone());
  p.morphTargetsRelative = g.morphTargetsRelative;
  if (g.index) p.setIndex(g.index.clone());
  h = mergeVertices(p, 1e-4);
  h.computeVertexNormals();
  HULLS.set(g, h);
  return h;
};

/** adds an outline hull to every (skinned) mesh under o; the hull follows skeleton + morph influences */
export const addInk = (o: THREE.Object3D, w = 0.012, opts?: InkOpts) => {
  const meshes: THREE.Mesh[] = [];
  o.traverse((c) => {
    if ((c as THREE.Mesh).isMesh && !c.userData.noInk && !c.userData.isInk && !c.userData.hull) meshes.push(c as THREE.Mesh);
  });
  const mat = inkMat(w, opts);
  for (const m of meshes) {
    const g = hullGeometry(m.geometry);
    let hull: THREE.Mesh;
    if ((m as THREE.SkinnedMesh).isSkinnedMesh) {
      const sm = m as THREE.SkinnedMesh;
      const hs = new THREE.SkinnedMesh(g, mat);
      hs.bind(sm.skeleton, sm.bindMatrix);
      hs.bindMode = sm.bindMode;
      hull = hs;
      hull.position.copy(m.position);
      hull.quaternion.copy(m.quaternion);
      hull.scale.copy(m.scale);
      m.parent!.add(hull);
      if (m.morphTargetInfluences) {
        hull.morphTargetInfluences = m.morphTargetInfluences;
        hull.morphTargetDictionary = m.morphTargetDictionary;
      }
    } else {
      hull = new THREE.Mesh(g, mat);
      m.add(hull);
      if (m.morphTargetInfluences) {
        hull.morphTargetInfluences = m.morphTargetInfluences;
        hull.morphTargetDictionary = m.morphTargetDictionary;
      }
    }
    hull.userData.isInk = true;
    hull.castShadow = false;
    hull.receiveShadow = false;
    hull.frustumCulled = false;
    m.userData.hull = hull;
  }
  return o;
};


function configureMap(tex: THREE.Texture, colorSpace: THREE.ColorSpace) {
  tex.colorSpace = colorSpace;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.anisotropy = 8;
  tex.needsUpdate = true;
  return tex;
}

/** Shared set-shot look controls: the shadow floor (per-channel fraction of albedo) and the rim strength.
 *  Defaults reproduce the approved look-dev exactly; the world rig lowers and cools them at night so
 *  unlit surfaces fall to moonlight and lanterns carry the frame. */
export const MH_LOOK = {
  floor: { value: new THREE.Color(0.3, 0.3, 0.3) },
  rim: { value: 0.29 },
  /** Darkest toon band (fraction of each light). 96/255 is the look-dev ramp; lower it so a point light falls off on its shadow side. */
  band: { value: 96 / 255 },
  rimColor: { value: new THREE.Color(1.0, 0.93, 0.79) },
  /** World direction the rim comes from (e.g. the moon). Zero = rim all round, as in look-dev. */
  rimDir: { value: new THREE.Vector3(0, 0, 0) },
};

/** Emissive materials whose glow is an orb (Pip's lantern spark), not a flat panel. */
const GLOW_FALLOFF = /^Pip_/;

/** The glTF occlusion slot carries our complete linear AO / wear / ramp-ID texture. */
export function toonFromBaked(source: THREE.MeshStandardMaterial) {
  if (!source.map || !source.aoMap) throw new Error(`Missing baked maps on ${source.name}`);
  const mask = configureMap(source.aoMap, THREE.NoColorSpace);
  const rawMR = source.roughnessMap ?? source.metalnessMap ?? null;
  const mrTex = rawMR ? configureMap(rawMR, THREE.NoColorSpace) : null;
  const mat = new THREE.MeshToonMaterial({
    color: source.color,
    map: configureMap(source.map, THREE.SRGBColorSpace),
    normalMap: source.normalMap ? configureMap(source.normalMap, THREE.NoColorSpace) : null,
    normalScale: source.normalScale,
    gradientMap: toonRamp(),
    emissive: source.emissive,
    emissiveMap: source.emissiveMap ? configureMap(source.emissiveMap, THREE.SRGBColorSpace) : null,
    emissiveIntensity: source.emissiveIntensity,
    side: THREE.FrontSide,
  });
  mat.name = source.name;
  mat.userData.mask = mask;
  if (source.emissiveMap && GLOW_FALLOFF.test(source.name)) mat.defines = { ...mat.defines, MH_GLOW_FALLOFF: "" };
  if (mrTex) mat.defines = { ...mat.defines, MH_HAS_PBR_MR: "" };
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.castMask = { value: mask };
    shader.uniforms.pbrMR = { value: mrTex };
    shader.uniforms.mhFloor = MH_LOOK.floor;
    shader.uniforms.mhRim = MH_LOOK.rim;
    shader.uniforms.mhBand = MH_LOOK.band;
    shader.uniforms.mhRimColor = MH_LOOK.rimColor;
    shader.uniforms.mhRimDir = MH_LOOK.rimDir;
    shader.fragmentShader = shader.fragmentShader.replace("#include <gradientmap_pars_fragment>", `
      uniform sampler2D gradientMap;
      uniform sampler2D castMask;
      uniform sampler2D pbrMR;
      uniform vec3 mhFloor;
      uniform float mhRim;
      uniform float mhBand;
      uniform vec3 mhRimColor;
      uniform vec3 mhRimDir;
      vec3 castChannels;
      vec3 pbrChannels;
      vec3 getGradientIrradiance(vec3 n, vec3 lightDir) {
        float facing = dot(n, lightDir) * 0.5 + 0.5;
        // Fur, knit, wood/paper and metal enter the light at different thresholds.
        float coord = clamp(facing + (castChannels.b - 0.5) * 0.14, 0.0, 1.0);
        // Same 4 levels as toonRamp(), but each step is a narrow smoothstep. A nearest-texel
        // step turns the piecewise-linear normal field into straight polygonal band edges
        // ("planes") wherever the facing gradient is shallow; 0.03 of facing hides that.
        float w = max(fwidth(coord) * 1.5, 0.03);
        float band = mhBand
          + (70.0 / 255.0) * smoothstep(0.25 - w, 0.25 + w, coord)
          + (58.0 / 255.0) * smoothstep(0.50 - w, 0.50 + w, coord)
          + (31.0 / 255.0) * smoothstep(0.75 - w, 0.75 + w, coord);
        vec3 tint = vec3(1.0);
        tint = mix(vec3(.80, .84, 1.0) * mix(.58, 1.0, castChannels.r), tint, smoothstep(0.25 - w, 0.25 + w, coord));
        tint += vec3(.18, .15, .10) * castChannels.g * smoothstep(0.75 - w, 0.75 + w, coord);
        return band * tint;
      }`)
      .replace("#include <lights_toon_pars_fragment>", `
        varying vec3 vViewPosition;
        struct ToonMaterial { vec3 diffuseColor; };
        void RE_Direct_Toon( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
          float pbrSSS = pbrChannels.r;
          float pbrRough = clamp(pbrChannels.g, 0.04, 1.0);
          float pbrMetal = clamp(pbrChannels.b, 0.0, 1.0);
          vec3 irradiance = getGradientIrradiance( geometryNormal, directLight.direction ) * directLight.color;
          // Warm subsurface scatter wrap across the light terminator for skin, ears & amphibians
          float ndl = dot( geometryNormal, directLight.direction );
          float sssBand = smoothstep( -0.35, 0.15, ndl ) * smoothstep( 0.45, -0.05, ndl );
          vec3 sssTint = vec3( 1.05, 0.52, 0.34 ) * pbrSSS * sssBand * 0.26 * directLight.color;
          vec3 diffAlbedo = material.diffuseColor * mix( 1.0, 0.46, pbrMetal );
          reflectedLight.directDiffuse += ( irradiance + sssTint ) * BRDF_Lambert( diffAlbedo );
          // Crisp stylized specular lobe separating glass, ceramic, leather, wood, metal & fur
          vec3 halfDir = normalize( directLight.direction + geometryViewDir );
          float ndh = max( dot( geometryNormal, halfDir ), 0.0 );
          float shininess = mix( 140.0, 7.0, pbrRough * pbrRough );
          float rawSpec = pow( ndh, shininess );
          float toonSpec = smoothstep( 0.42, 0.62, rawSpec );
          float specNonMetal = pow( 1.0 - pbrRough, 3.0 ) * 0.44;
          float specStrength = mix( specNonMetal, 0.60, pbrMetal );
          vec3 specTint = mix( vec3( 1.0 ), material.diffuseColor * 1.15 + vec3( 0.15 ), pbrMetal );
          reflectedLight.directSpecular += toonSpec * specStrength * specTint * directLight.color;
        }
        void RE_IndirectDiffuse_Toon( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
          float pbrMetal = clamp( pbrChannels.b, 0.0, 1.0 );
          vec3 diffAlbedo = material.diffuseColor * mix( 1.0, 0.62, pbrMetal );
          reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( diffAlbedo );
        }
        #define RE_Direct RE_Direct_Toon
        #define RE_IndirectDiffuse RE_IndirectDiffuse_Toon`)
      .replace("#include <lights_toon_fragment>", `
        castChannels = texture2D(castMask, vMapUv).rgb;
        pbrChannels = vec3(0.0, 0.55, 0.0);
        #ifdef MH_HAS_PBR_MR
          pbrChannels = texture2D(pbrMR, vMapUv).rgb;
        #endif
        #include <lights_toon_fragment>`)
      .replace("#include <emissivemap_fragment>", `#include <emissivemap_fragment>
        #ifdef MH_GLOW_FALLOFF
          // Glow orbs: bright pale core falling to a warm amber edge instead of a flat disc.
          float glowFacing = clamp(dot(normalize(normal), normalize(vViewPosition)), 0.0, 1.0);
          totalEmissiveRadiance *= mix(vec3(.85, .42, .12), vec3(1.0, .86, .62), glowFacing * glowFacing)
            * mix(.25, 1.0, pow(glowFacing, 1.5));
        #endif`)
      .replace("#include <opaque_fragment>", `
        outgoingLight += reflectedLight.directSpecular;
        // Night readability floor (MH_LOOK.floor, 30% of albedo by default): lift only what falls below it (night shadow
        // sides); lit dusk surfaces are well above it and do not change.
        outgoingLight = max(outgoingLight, diffuseColor.rgb * mhFloor);
        float rim = smoothstep(.55,.87,1.0-max(0.0,dot(normalize(normal),normalize(vViewPosition))));
        // Directional rim (moonlight on the far side) when mhRimDir is set; all round otherwise.
        if (dot(mhRimDir, mhRimDir) > 1e-6) {
          vec3 rimDirView = normalize((viewMatrix * vec4(mhRimDir, 0.0)).xyz);
          rim *= smoothstep(-0.15, 0.55, dot(normalize(normal), rimDirView));
        }
        outgoingLight += rim * mhRim * diffuseColor.rgb * mhRimColor;
        #include <opaque_fragment>`);
  };
  mat.customProgramCacheKey = () =>
    "mosshollow-mask-v6"
    + (mat.defines?.MH_GLOW_FALLOFF !== undefined ? "-glow" : "")
    + (mat.defines?.MH_HAS_PBR_MR !== undefined ? "-mr" : "");
  return mat;
}

/** Apply to an instance with its own skeleton after GLTFLoader has loaded all images.
 *  `ink` overrides the distance scaling of the outline (set shots use a larger refDist so lines hold at 8-60 m). */
export function applyMosshollowLook(root: THREE.Object3D, widthPx = 2.25, ink: Omit<InkOpts, "widthPx"> = {}) {
  const converted = new Map<THREE.Material, THREE.MeshToonMaterial>();
  const thin: THREE.Mesh[] = [];
  const convert = (src: THREE.Material) => {
    if ((src as THREE.MeshToonMaterial).isMeshToonMaterial) return src;
    let mat = converted.get(src);
    if (!mat) {
      mat = toonFromBaked(src as THREE.MeshStandardMaterial);
      converted.set(src, mat);
    }
    return mat;
  };
  root.traverse((node) => {
    const mesh = node as THREE.Mesh;
    if (!mesh.isMesh || mesh.userData.isInk) return;
    mesh.material = Array.isArray(mesh.material) ? mesh.material.map(convert) : convert(mesh.material);
    // Fine ink-colored features already supply their own line.
    if (/glint|whisker|freckle|follicle|stitch|barb|eyelid|front teeth|tongue|pupil|mouth.aperture/i.test(mesh.name)) mesh.userData.noInk=true;
    // Paper-thin wings get a thinner, separate hull so the edge stays clean.
    if (/^(fore|hind)wing/i.test(mesh.name) && !mesh.userData.noInk) { mesh.userData.noInk=true; thin.push(mesh); }
    mesh.frustumCulled=false;
  });
  addInk(root, .012, {...ink, widthPx});
  for (const mesh of thin) {
    mesh.userData.noInk=false;
    addInk(mesh, .012, {...ink, widthPx: widthPx * 0.45});
  }
  return root;
}

