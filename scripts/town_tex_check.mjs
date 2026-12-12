import { readFile, readdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../public/mosshollow_town/", import.meta.url));
const SUPPORT_CAST = [
  "nana_clover", "ottilie_hush", "barnaby", "rook",
  "lottie", "mossback", "thistle", "vesper",
  "ivy", "sorrel", "posy", "kip",
  "nettle", "odo", "quill", "heron",
  "juniper", "umber", "wick", "xyla", "yarrow", "zinnia",
];
const SUPPORT_MORPHS = [
  "JawOpen", "Blink", "Blink_L", "Blink_R", "GazeX", "GazeY",
  "BrowRaise_L", "BrowRaise_R", "BrowTilt_L", "BrowTilt_R",
  "Smile", "Frown", "Surprise", "Concern", "Anger", "Curiosity",
  "AA", "EE", "OH", "MBP", "FV", "IH", "OU", "CH", "Tongue",
];
const CORE_BONES = [
  "root", "hips", "spine1", "spine2", "chest", "neck", "head",
  "upperarm_L", "forearm_L", "hand_L", "upperarm_R", "forearm_R", "hand_R",
  "thigh_L", "shin_L", "foot_L", "toe_L", "thigh_R", "shin_R", "foot_R", "toe_R",
  "sec_tail_0",
];

const pngMagic = Buffer.from("89504e470d0a1a0a", "hex");
const issues = [];
const count = new Intl.NumberFormat("en-US");

async function listGlbs(dir) {
  const entries = await readdir(dir, { withFileTypes: true });
  const lists = await Promise.all(entries.map(async (entry) => {
    const target = path.join(dir, entry.name);
    if (entry.isDirectory()) return listGlbs(target);
    return entry.isFile() && entry.name.toLowerCase().endsWith(".glb") ? [target] : [];
  }));
  return lists.flat().sort();
}

function readGlb(buffer) {
  if (buffer.length < 20 || buffer.toString("ascii", 0, 4) !== "glTF" || buffer.readUInt32LE(4) !== 2 || buffer.readUInt32LE(8) !== buffer.length) {
    throw new Error("Invalid glTF 2.0 binary header");
  }
  const jsonLength = buffer.readUInt32LE(12);
  const end = 20 + jsonLength;
  const gltf = JSON.parse(buffer.toString("utf8", 20, end));
  const binLength = buffer.readUInt32LE(end);
  return { gltf, bin: buffer.subarray(end + 8, end + 8 + binLength) };
}

function imageSize(gltf, bin, image) {
  const view = gltf.bufferViews?.[image.bufferView];
  const start = view?.byteOffset ?? 0;
  const data = bin.subarray(start, start + view.byteLength);
  if (image.mimeType !== "image/png" || !data.subarray(0, 8).equals(pngMagic) || data.toString("ascii", 12, 16) !== "IHDR") {
    throw new Error("Atlas must be a PNG with an IHDR");
  }
  return [data.readUInt32BE(16), data.readUInt32BE(20)];
}

function materialSlots(material) {
  return [
    { role: "albedo", binding: material.pbrMetallicRoughness?.baseColorTexture, space: "sRGB", required: true },
    { role: "mr", binding: material.pbrMetallicRoughness?.metallicRoughnessTexture, space: "linear" },
    { role: "mask", binding: material.occlusionTexture, space: "linear", required: true },
    { role: "normal", binding: material.normalTexture, space: "linear", required: true },
    { role: "emissive", binding: material.emissiveTexture, space: "sRGB" },
  ];
}

const isPOT = (n) => n > 0 && (n & (n - 1)) === 0;

async function auditChar(file, relName) {
  const slug = path.basename(relName, ".glb");
  const isSupport = SUPPORT_CAST.includes(slug);
  const isHero = slug === "Tansy";
  const isCrowd = slug === "MeadowMouse";
  const problem = (m) => issues.push(`${relName}: ${m}`);

  const buffer = await readFile(file);
  const { gltf, bin } = readGlb(buffer);
  const { materials = [], images = [], textures = [], meshes = [], nodes = [], skins = [] } = gltf;

  const limit = isCrowd ? 2_000_000 : 15_000_000;
  if (buffer.length >= limit) problem(`GLB ${buffer.length} >= ${limit}`);
  if (!materials.length) problem("No authored materials");

  const textureRoles = textures.map(() => new Map());
  const imagesUsed = images.map(() => new Map());

  for (const [index, material] of materials.entries()) {
    const label = `material #${index} ${material.name || "(unnamed)"}`;
    if (!material.name || /^(default(?:[ _.-]?(?:material|grey|gray))?|material)(?:[._ -]\d+)?$/i.test(material.name)) {
      problem(`${label} uses a default material name`);
    }
    for (const { role, binding, space, required } of materialSlots(material)) {
      if (!binding) { if (required) problem(`${label} missing ${role} map`); continue; }
      const tex = textures[binding.index];
      if (!tex || !images[tex.source]) { problem(`${label} invalid ${role} ref`); continue; }
      textureRoles[binding.index].set(role, space);
      imagesUsed[tex.source].set(role, space);
    }
  }

  images.forEach((image, index) => {
    const [w, h] = imageSize(gltf, bin, image);
    const spaces = new Set(imagesUsed[index].values());
    if (!isPOT(w) || !isPOT(h) || w > 2048 || h > 2048) problem(`image #${index} invalid size ${w}x${h}`);
    if (isSupport && (w !== 2048 || h !== 2048)) problem(`image #${index} SUPPORT expected 2048x2048, got ${w}x${h}`);
    if (isHero && (w !== 1024 || h !== 1024)) problem(`image #${index} HERO expected 1024x1024, got ${w}x${h}`);
    if (isCrowd && (w > 512 || h > 512)) problem(`image #${index} crowd expected <=512, got ${w}x${h}`);
    if (spaces.size > 1) problem(`image #${index} mixed sRGB/linear`);
  });

  textures.forEach((tex, idx) => {
    if (!images[tex.source] || !textureRoles[idx].size) problem(`texture #${idx} invalid/unassigned`);
  });

  const targetNames = new Set();
  const triangles = meshes.reduce((sum, mesh) => sum + mesh.primitives.reduce((acc, prim) => {
    for (const tn of mesh.extras?.targetNames ?? []) targetNames.add(tn);
    if (!materials[prim.material]) problem(`mesh ${mesh.name} missing material`);
    const accessor = gltf.accessors?.[prim.indices ?? prim.attributes.POSITION];
    return acc + (accessor?.count ?? 0) / 3;
  }, 0), 0);

  if (isSupport && (triangles < 10_000 || triangles > 34_000)) problem(`SUPPORT tris ${triangles} outside 10k..34k`);
  if (isHero && (triangles < 18_000 || triangles > 25_000)) problem(`HERO tris ${triangles} outside 18k..25k`);
  if (isCrowd && (triangles < 3_000 || triangles > 6_000)) problem(`CROWD tris ${triangles} outside 3k..6k`);

  if (isSupport) {
    if (!skins.length) problem("Missing skin");
    const jointNames = new Set((skins[0]?.joints ?? []).map((j) => nodes[j]?.name));
    for (const b of CORE_BONES) if (!jointNames.has(b)) problem(`Missing joint ${b}`);
    if (slug === "umber") for (const b of ["wing_L", "wing_R"]) if (!jointNames.has(b)) problem(`Missing ${b}`);
    if (slug === "xyla") for (const b of ["wing_top_L", "wing_top_R", "wing_bot_L", "wing_bot_R"]) if (!jointNames.has(b)) problem(`Missing ${b}`);
    for (const m of SUPPORT_MORPHS) if (!targetNames.has(m)) problem(`Missing morph ${m}`);
  }
  console.log(`OK  ${relName.padEnd(28)} ${count.format(buffer.length).padStart(10)} B  ${count.format(triangles).padStart(7)} tris  ${skins[0]?.joints?.length ?? 0} joints  ${targetNames.size} morphs`);
}

const files = await listGlbs(path.join(root, "chars"));
const names = files.map((f) => path.relative(root, f).split(path.sep).join("/"));
for (const s of SUPPORT_CAST) {
  if (!names.includes(`chars/${s}.glb`)) issues.push(`chars/${s}.glb: missing GLB`);
}
for (let i = 0; i < files.length; i++) {
  try { await auditChar(files[i], names[i]); } catch (e) { issues.push(`${names[i]}: ${e.message}`); }
}
console.log(`\n${files.length} char GLBs checked | ${issues.length} issues`);
if (issues.length) {
  for (const issue of issues) console.error(`FAIL  ${issue}`);
  process.exitCode = 1;
}
