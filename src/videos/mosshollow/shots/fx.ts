// Story props and VFX for the shots (STEP 5.4). All procedural: toon materials on our ramp, canvas-painted cards,
// HDR emissives (> 1.0) that the bloom in post.ts picks up. Every animated value is a pure function of the frame.
import * as THREE from "three";
import { applyMosshollowLook, INK, toonRamp } from "../mats";
import { CAST_INK } from "../world";

export const toon = (color: string, o: Partial<THREE.MeshToonMaterialParameters> = {}) =>
  new THREE.MeshToonMaterial({ color, gradientMap: toonRamp(), ...o });
/** Unlit HDR glow (values above 1 bloom). */
export const glowMat = (rgb: [number, number, number], o: Partial<THREE.MeshBasicMaterialParameters> = {}) =>
  new THREE.MeshBasicMaterial({ color: new THREE.Color(...rgb), toneMapped: false, ...o });

const seeded = (seed: number) => () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
const hash = (n: number) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

let SOFT: THREE.CanvasTexture | null = null;
/** Soft round sprite (glow halos, smoke puffs). */
export const softTex = () => {
  if (SOFT) return SOFT;
  const c = document.createElement("canvas"); c.width = c.height = 128;
  const g = c.getContext("2d")!;
  const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  gr.addColorStop(0, "rgba(255,255,255,1)"); gr.addColorStop(0.4, "rgba(255,255,255,0.55)"); gr.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
  SOFT = new THREE.CanvasTexture(c); SOFT.colorSpace = THREE.SRGBColorSpace;
  return SOFT;
};
let PUFF: THREE.CanvasTexture | null = null;
/** Cartoon smoke puff: lumpy round blob with a darker ink rim, painted once. */
const puffTex = () => {
  if (PUFF) return PUFF;
  const c = document.createElement("canvas"); c.width = c.height = 256;
  const g = c.getContext("2d")!;
  const r = seeded(5);
  const blobs = Array.from({ length: 7 }, (_, i) => ({ x: 128 + Math.cos(i * 0.9) * 48 * r(), y: 128 + Math.sin(i * 1.3) * 40 * r(), s: 50 + 30 * r() }));
  g.fillStyle = INK; for (const b of blobs) { g.beginPath(); g.arc(b.x, b.y, b.s + 6, 0, Math.PI * 2); g.fill(); }
  g.fillStyle = "#9a97a6"; for (const b of blobs) { g.beginPath(); g.arc(b.x, b.y, b.s, 0, Math.PI * 2); g.fill(); }
  g.fillStyle = "#c4c1cd"; for (const b of blobs) { g.beginPath(); g.arc(b.x - b.s * 0.25, b.y - b.s * 0.3, b.s * 0.55, 0, Math.PI * 2); g.fill(); }
  PUFF = new THREE.CanvasTexture(c); PUFF.colorSpace = THREE.SRGBColorSpace;
  return PUFF;
};

export const halo = (rgb: [number, number, number], size: number) => {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: softTex(), color: new THREE.Color(...rgb), transparent: true, depthWrite: false, toneMapped: false, blending: THREE.AdditiveBlending }));
  s.scale.setScalar(size); s.userData.noCount = true; s.renderOrder = 5;
  return s;
};

/** A tiny warm glow (sprite + small point light): the answer to a knock. set(k) 0 = off .. 1 = full. */
export function makeSpark() {
  const g = new THREE.Group(); g.name = "Spark";
  const s = halo([1.5, 1.0, 0.5], 0.3), core = halo([1.7, 1.4, 0.9], 0.07);
  const light = new THREE.PointLight("#ffc070", 0, 1.8, 2);
  g.add(s, core, light);
  return { group: g, light, set(k: number, f = 0, size = 1) {
    const fl = 0.92 + 0.08 * Math.sin(f * 0.9) * Math.sin(f * 0.37 + 1);
    s.material.opacity = 0.75 * k * fl; core.material.opacity = 0.95 * k;
    s.scale.setScalar(0.3 * size * (0.6 + 0.4 * k)); core.scale.setScalar(0.07 * size);
    light.intensity = 1.4 * k * fl * size; g.visible = k > 0.005;
  } };
}

/** A small hinged door hatch (knock shots): a wooden flap on a hinge at its left edge, warm light behind it.
 *  Group origin = hatch centre on the wall, +z = out of the wall. set(open 0..1, glow 0..1). */
export function makeHatch() {
  const g = new THREE.Group(); g.name = "Hatch";
  const w = 0.26, h = 0.3;
  const back = new THREE.Mesh(new THREE.PlaneGeometry(w * 0.92, h * 0.92), new THREE.MeshBasicMaterial({ color: "#000000", toneMapped: false }));
  back.position.z = 0.004;
  const frame = new THREE.Mesh(new THREE.BoxGeometry(w + 0.06, h + 0.06, 0.02), toon("#5b3a24")); frame.position.z = -0.004;
  const hinge = new THREE.Group(); hinge.position.set(-w / 2, 0, 0.02);
  const flap = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.025), toon("#8a5a36")); flap.position.x = w / 2;
  const knob = new THREE.Mesh(new THREE.SphereGeometry(0.014, 10, 8), toon("#d6a54a")); knob.position.set(w - 0.04, 0, 0.018);
  flap.add(knob); hinge.add(flap);
  const glow = halo([1.5, 1.0, 0.5], 0.45); glow.position.z = 0.03;
  g.add(frame, back, hinge, glow);
  return { group: g, set(open: number, k: number) {
    hinge.rotation.y = -1.9 * open; // swings out toward the viewer's left
    (back.material as THREE.MeshBasicMaterial).color.setRGB(1.0 * k, 0.62 * k, 0.28 * k);
    glow.material.opacity = 0.45 * k * open; glow.visible = k * open > 0.01;
  } };
}

/** A thread of light: N soft beads along a bow from a gift to Pip. u = how far the head has travelled (0..1),
 *  k = brightness; the tail trails ~40% behind the head and the whole thread fades with k. */
export function makeThread(n = 26) {
  const g = new THREE.Group(); g.name = "Thread";
  const beads = Array.from({ length: n }, () => halo([1.6, 1.15, 0.55], 0.08));
  g.add(...beads);
  const p = new THREE.Vector3();
  return { group: g, set(a: THREE.Vector3, b: THREE.Vector3, u: number, k: number, f = 0, bow = 0.25) {
    g.visible = k > 0.005;
    const mid = a.clone().lerp(b, 0.5); mid.y += bow;
    beads.forEach((s, i) => {
      const t = u - 0.4 * (i / (n - 1)); // bead i trails the head
      const vis = t >= 0 && t <= 1;
      s.visible = vis && g.visible;
      if (!vis) return;
      const w = 1 - t;
      p.copy(a).multiplyScalar(w * w).addScaledVector(mid, 2 * w * t).addScaledVector(b, t * t);
      p.x += 0.012 * Math.sin(f * 0.8 + i * 1.3); p.y += 0.012 * Math.cos(f * 0.7 + i * 1.7);
      s.position.copy(p);
      const head = 1 - i / (n - 1);
      s.material.opacity = Math.min(1, k * (0.5 + 0.6 * head));
      s.scale.setScalar(0.07 + 0.09 * head);
    });
  } };
}

/** A lit candle in a little clay dish; the flame flickers with the frame. */
export function makeCandle(ink: number) {
  const g = new THREE.Group(); g.name = "Candle";
  const dish = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.07, 0.035, 20), toon("#a7643f")); dish.position.y = 0.0175;
  const wax = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.038, 0.16, 16), toon("#f3e6c8")); wax.position.y = 0.035 + 0.08;
  const drip = new THREE.Mesh(new THREE.SphereGeometry(0.02, 10, 8), toon("#f6ecd4")); drip.position.set(0.03, 0.17, 0.01); drip.scale.set(0.8, 1.6, 0.8);
  const wick = new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.004, 0.025, 6), toon("#2a1d1f")); wick.position.y = 0.205; wick.userData.noInk = true;
  g.add(dish, wax, drip, wick);
  applyMosshollowLook(g, ink, CAST_INK);
  const flame = new THREE.Mesh(new THREE.SphereGeometry(0.022, 14, 10), glowMat([3.2, 2.1, 0.8]));
  flame.scale.set(1, 1.9, 1); flame.position.y = 0.245;
  const glow = halo([1.4, 0.8, 0.3], 0.35); glow.position.y = 0.245;
  const light = new THREE.PointLight("#ffb46a", 0, 2.2, 2); light.position.y = 0.3;
  g.add(flame, glow, light);
  return {
    group: g, light,
    /** hot < 1 cools the flame core and halo (close-ups, G5) */
    set(frame: number, lit: number, hot = 1) {
      const f = 1 + 0.12 * Math.sin(frame * 1.7) + 0.07 * Math.sin(frame * 3.1 + 1);
      flame.visible = glow.visible = lit > 0.02;
      (flame.material as THREE.MeshBasicMaterial).color.setRGB(3.2 * hot, 2.1 * hot, 0.8 * hot);
      flame.scale.set(lit, 1.9 * lit * f, lit);
      glow.material.opacity = 0.9 * lit * hot; glow.scale.setScalar(0.35 * f);
      light.intensity = 1.6 * lit * f;
    },
  };
}

/** A glass jar of fireflies with a cork lid; flecks drift inside and the jar glows. */
export function makeJar(ink: number) {
  const g = new THREE.Group(); g.name = "FireflyJar";
  const inner = new THREE.Group();
  const glass = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.085, 0.2, 24, 1, true), new THREE.MeshBasicMaterial({ color: "#a8dcd8", transparent: true, opacity: 0.13, side: THREE.FrontSide, depthWrite: false, toneMapped: false }));
  glass.position.y = 0.1; glass.userData.noInk = true; glass.renderOrder = 4;
  const base = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.085, 0.015, 24), toon("#9fc9cc")); base.position.y = 0.0075;
  const neck = new THREE.Mesh(new THREE.TorusGeometry(0.072, 0.012, 8, 24), toon("#9fc9cc")); neck.rotation.x = Math.PI / 2; neck.position.y = 0.205;
  const cork = new THREE.Mesh(new THREE.CylinderGeometry(0.066, 0.06, 0.05, 18), toon("#b98b5a")); cork.position.y = 0.235;
  const twine = new THREE.Mesh(new THREE.TorusGeometry(0.075, 0.006, 6, 24), toon("#d9c49a")); twine.rotation.x = Math.PI / 2; twine.position.y = 0.195; twine.userData.noInk = true;
  inner.add(base, neck, cork, twine);
  applyMosshollowLook(inner, ink, CAST_INK);
  // v7: read as glass, not a white block: an ink silhouette behind the pane, a faint tint, a soft (small) inner glow
  const outline = new THREE.Mesh(new THREE.CylinderGeometry(0.087, 0.092, 0.205, 24, 1, true), new THREE.MeshBasicMaterial({ color: "#1a1410", side: THREE.BackSide }));
  outline.position.y = 0.1; outline.userData.noInk = true;
  const rim = new THREE.Mesh(new THREE.TorusGeometry(0.081, 0.006, 6, 24), new THREE.MeshBasicMaterial({ color: "#dff4f2" })); rim.rotation.x = Math.PI / 2; rim.position.y = 0.012; rim.userData.noInk = true;
  g.add(inner, outline, rim, glass);
  const N = 9, r = seeded(31);
  const seeds = Array.from({ length: N }, () => [r(), r(), r(), r()]);
  const flies = seeds.map(() => { const m = new THREE.Mesh(new THREE.SphereGeometry(0.011, 8, 6), glowMat([2.2, 2.0, 0.7])); g.add(m); return m; });
  const glow = halo([0.6, 0.55, 0.2], 0.26); glow.position.y = 0.1; g.add(glow);
  const light = new THREE.PointLight("#e9f08a", 0, 2.4, 2); light.position.y = 0.12; g.add(light);
  return {
    group: g,
    set(frame: number, lit: number) {
      const t = frame / 30;
      flies.forEach((m, i) => {
        const [a, b, c, d] = seeds[i];
        const ang = t * (0.8 + a) + d * 6.28;
        m.position.set(Math.cos(ang) * 0.062 * (0.35 + 0.65 * b), 0.04 + 0.13 * (0.5 + 0.5 * Math.sin(t * (1.1 + c) + a * 9)), Math.sin(ang) * 0.062 * (0.35 + 0.65 * b));
        const blink = 0.4 + 0.6 * Math.max(0, Math.sin(t * (3 + 2 * c) + d * 20));
        m.scale.setScalar(Math.max(0.01, lit * blink));
      });
      glow.material.opacity = 0.2 * lit; light.intensity = 0.7 * lit;
    },
  };
}

/** A small glowing mushroom (teal-gold cap) on a bark chip. */
export function makeMushroom(ink: number) {
  const g = new THREE.Group(); g.name = "GlowMushroom";
  const chip = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.085, 0.02, 9), toon("#6b4a36")); chip.position.y = 0.01; chip.scale.z = 0.7;
  const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.022, 0.09, 12), toon("#efe3c6")); stem.position.y = 0.065;
  const body = new THREE.Group(); body.add(chip, stem);
  applyMosshollowLook(body, ink, CAST_INK);
  const capGeo = new THREE.SphereGeometry(0.055, 20, 12, 0, Math.PI * 2, 0, Math.PI / 2);
  const cap = new THREE.Mesh(capGeo, glowMat([0.4, 1.5, 1.3])); cap.position.y = 0.105; cap.scale.y = 0.75;
  const under = new THREE.Mesh(new THREE.CircleGeometry(0.055, 20), glowMat([0.25, 0.9, 0.8], { side: THREE.DoubleSide })); under.rotation.x = Math.PI / 2; under.position.y = 0.106;
  const spots = [0, 1, 2, 3].map((i) => { const s = new THREE.Mesh(new THREE.SphereGeometry(0.008, 8, 6), glowMat([3, 3, 2.2])); const a = i * 1.7; s.position.set(Math.cos(a) * 0.03, 0.135 + (i % 2) * 0.004, Math.sin(a) * 0.03); return s; });
  const glow = halo([0.25, 1.0, 0.85], 0.42); glow.position.y = 0.11;
  const light = new THREE.PointLight("#7ff0d8", 0, 2.0, 2); light.position.y = 0.14;
  g.add(body, cap, under, ...spots, glow, light);
  const capColor = new THREE.Color(0.4, 1.5, 1.3);
  return {
    group: g,
    set(frame: number, lit: number) {
      const k = lit * (0.9 + 0.1 * Math.sin(frame * 0.2));
      (cap.material as THREE.MeshBasicMaterial).color.copy(capColor).multiplyScalar(0.25 + 0.75 * k);
      glow.material.opacity = 0.85 * k; light.intensity = 1.3 * k;
    },
  };
}

/** Painted card (canvas) on a plane, with the art's own ink line. */
function card(w: number, h: number, paint: (g: CanvasRenderingContext2D, W: number, H: number) => void, o: Partial<THREE.MeshBasicMaterialParameters> = {}) {
  const c = document.createElement("canvas"); c.width = 256; c.height = Math.round(256 * h / w);
  paint(c.getContext("2d")!, c.width, c.height);
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, transparent: true, alphaTest: 0.05, side: THREE.DoubleSide, ...o }));
  m.userData.noCount = true;
  return m;
}

/** The unseen neighbour's paw: a flat paper cut-out (story-book style), knitted cuff + four toe beans. */
export const makePawCard = () => card(0.16, 0.3, (g, W, H) => {
  const fur = "#8a6a55";
  g.lineWidth = 6; g.strokeStyle = INK; g.fillStyle = fur;
  g.beginPath(); g.ellipse(W / 2, H * 0.3, W * 0.36, H * 0.24, 0, 0, Math.PI * 2); g.rect(W * 0.2, H * 0.3, W * 0.6, H * 0.5); g.fill();
  g.beginPath(); g.ellipse(W / 2, H * 0.3, W * 0.36, H * 0.24, 0, Math.PI, Math.PI * 2); g.stroke();
  g.beginPath(); g.moveTo(W * 0.14, H * 0.3); g.lineTo(W * 0.2, H * 0.8); g.moveTo(W * 0.86, H * 0.3); g.lineTo(W * 0.8, H * 0.8); g.stroke();
  g.fillStyle = "#f0c9b4";
  for (const [x, y, r] of [[0.32, 0.16, 0.07], [0.5, 0.12, 0.075], [0.68, 0.16, 0.07], [0.5, 0.32, 0.13]] as const) { g.beginPath(); g.arc(W * x, H * y, W * r, 0, Math.PI * 2); g.fill(); }
  g.fillStyle = "#c95f4a"; g.fillRect(W * 0.16, H * 0.72, W * 0.68, H * 0.24);
  g.strokeStyle = INK; g.lineWidth = 5; g.strokeRect(W * 0.16, H * 0.72, W * 0.68, H * 0.24);
  g.strokeStyle = "#e9a08e"; g.lineWidth = 3; for (let i = 0; i < 6; i++) { g.beginPath(); g.moveTo(W * (0.22 + i * 0.11), H * 0.74); g.lineTo(W * (0.22 + i * 0.11), H * 0.94); g.stroke(); }
});

/** Warm-lit curtain card for the round window (gingham, gathered), with a hard ink edge. */
export const makeCurtainCard = () => card(0.36, 0.42, (g, W, H) => {
  g.fillStyle = "#ffd9a0"; g.fillRect(0, 0, W, H);
  g.fillStyle = "rgba(230,140,90,0.45)";
  for (let i = 0; i < 8; i++) g.fillRect((i * W) / 8, 0, W / 16, H);
  for (let i = 0; i < 9; i++) g.fillRect(0, (i * H) / 9, W, H / 18);
  g.fillStyle = "rgba(120,60,40,0.25)";
  for (let i = 0; i < 6; i++) { g.beginPath(); g.ellipse((i + 0.5) * W / 6, H / 2, W / 40, H / 2, 0, 0, Math.PI * 2); g.fill(); }
}, { toneMapped: false });

/** Grey cough puffs: a burst of 4 cartoon smoke blobs that swell, drift up and fade. */
export function makePuffs() {
  const g = new THREE.Group(); g.name = "Puffs";
  const r = seeded(77);
  const ps = Array.from({ length: 5 }, (_, i) => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: puffTex(), color: "#9a9aa6", transparent: true, depthWrite: false }));
    s.userData = { dx: (r() - 0.5) * 0.35, dy: 0.25 + 0.3 * r(), delay: i * 2.5, size: 0.22 + 0.12 * r(), noCount: true };
    s.renderOrder = 6; g.add(s); return s;
  });
  return {
    group: g,
    /** age in frames since the cough (negative = not yet) */
    set(age: number, scale = 1) {
      for (const s of ps) {
        const a = age - s.userData.delay;
        s.visible = a >= 0 && a < 55;
        if (!s.visible) continue;
        const u = a / 55;
        s.position.set(s.userData.dx * Math.min(1, u * 3) * scale, s.userData.dy * u * scale, 0);
        s.scale.setScalar(s.userData.size * scale * (0.3 + 1.2 * Math.sqrt(Math.min(1, u * 2.5))));
        s.material.opacity = u < 0.6 ? 1 : 1 - (u - 0.6) / 0.4;
        s.material.rotation = s.userData.dx * 4 + u;
      }
    },
  };
}

/** Free fireflies drifting over the water (S20): HDR points on slow seeded paths. */
export function makeFireflies(n: number, box: { x: [number, number]; y: [number, number]; z: [number, number] }) {
  const g = new THREE.Group();
  const seeds = Array.from({ length: n }, (_, i) => [hash(i + 1), hash(i * 7 + 3), hash(i * 13 + 5), hash(i * 3 + 11)]);
  const ms = seeds.map(() => { const m = new THREE.Mesh(new THREE.SphereGeometry(0.03, 8, 6), glowMat([3.5, 3.1, 1.2])); m.userData.noCount = true; g.add(m); return m; });
  return {
    group: g,
    set(frame: number, lit = 1) {
      const t = frame / 30;
      ms.forEach((m, i) => {
        const [a, b, c, d] = seeds[i];
        m.position.set(
          box.x[0] + (box.x[1] - box.x[0]) * ((a + t * 0.02 * (0.5 + b)) % 1),
          box.y[0] + (box.y[1] - box.y[0]) * (0.5 + 0.5 * Math.sin(t * (0.4 + c) + d * 6)),
          box.z[0] + (box.z[1] - box.z[0]) * (0.5 + 0.5 * Math.sin(t * (0.2 + d * 0.3) + a * 6)),
        );
        m.scale.setScalar(Math.max(0.01, lit * (0.3 + 0.7 * Math.max(0, Math.sin(t * (1.5 + c) + b * 20)))));
      });
    },
  };
}
