import type { CastRig } from "./rig";
import type { TownBody, TownPose, V3 } from "./pose";

export type MovementSpec = {
  slug: string;
  name: string;
  species: string;
  batch: 0 | 1 | 2 | 3 | 4 | 5;
  glb: string;
  footType: string;
  moveType: string;
  /** Scroll speed (m/s) for the ground track markers so travel reads cleanly without foot-sliding. */
  travelSpeed: number;
  /** True for airborne/levitating characters (low-angle foot cam keeps ground + shadow visible). */
  airborne?: boolean;
  /** Extra camera distance multiplier if the character is wide/flying (e.g. Xyla wings, Heron height). */
  camDistMul?: number;
  evalPose: (body: TownBody, u: number, rig?: CastRig) => TownPose;
};

const TAU = Math.PI * 2;
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smooth = (t: number) => {
  const c = clamp(t);
  return c * c * (3 - 2 * c);
};

type GaitOpts = {
  cycles: number; // integer full L+R cycles in 1.5 s for exact loop
  stride: number; // fraction of leg length
  lift: number;   // fraction of leg length
  stance?: number;
  bob?: number;   // fraction of leg length
  sway?: number;  // lateral hip sway (fraction of leg length)
  hipRoll?: number;
  lean?: number;
  twist?: number;
  waddle?: number;
  squashAmp?: number;
  heelTilt?: number;
  toePoint?: number;
  kneeOut?: number;
  armSwingL?: number; // fraction of arm length (+Z swing)
  armSwingR?: number;
  headBob?: number;
  headYawAmp?: number;
  headRollAmp?: number;
  tailYaw?: number;
  tailPitch?: number;
  crouch?: number; // fraction of leg length
};

/** Exact seamless bipedal gait over u in [0, 1] with planted stance & zero foot-slide. */
function walkPose(body: TownBody, u: number, o: GaitOpts): TownPose {
  const ci = body.info;
  const leg = Math.max(0.12, ci.leg);
  const arm = Math.max(0.12, ci.arm);
  const stride = o.stride * leg;
  const lift = o.lift * leg;
  const stance = o.stance ?? 0.58;
  const cyc = (u * o.cycles) % 1;

  const legAt = (ph: number): { dy: number; dz: number; pitch: number; toe: number; yaw: number } => {
    const p = ((ph % 1) + 1) % 1;
    if (p < stance) {
      // Planted foot sweeps straight backward along the moving floor from +0.5*stride to -0.5*stride.
      const s = p / stance;
      const dz = (0.5 - s) * stride;
      if (s < 0.16) {
        const pitch = -(o.heelTilt ?? 0.28) * (1 - s / 0.16);
        return { dy: 0, dz, pitch, toe: -pitch * 0.25, yaw: 0 };
      }
      if (s > 0.72) {
        const pitch = (o.toePoint ?? 0.35) * ((s - 0.72) / 0.28);
        return { dy: 0, dz, pitch, toe: -pitch * 0.88, yaw: 0 };
      }
      return { dy: 0, dz, pitch: 0, toe: 0, yaw: 0 };
    }
    const s = (p - stance) / (1 - stance);
    const dz = (-0.5 + smooth(s)) * stride;
    const dy = Math.sin(s * Math.PI) * lift;
    const pitch = Math.sin(s * Math.PI) * (o.toePoint ?? 0.45) - (s > 0.7 ? (o.heelTilt ?? 0.25) * ((s - 0.7) / 0.3) : 0);
    const toe = -0.18 * Math.sin(s * Math.PI);
    return { dy, dz, pitch, toe, yaw: 0 };
  };

  const L = legAt(cyc);
  const R = legAt(cyc + 0.5);
  const ph = cyc * TAU;
  const bob = -(o.crouch ?? 0) * leg + Math.abs(Math.sin(ph)) * (o.bob ?? 0.06) * leg;
  const sway = Math.sin(ph) * (o.sway ?? 0.04) * leg;
  const roll = Math.sin(ph) * (o.waddle ?? 0.05);
  const hipR = Math.sin(ph) * (o.hipRoll ?? 0.06);
  const twist = Math.cos(ph) * (o.twist ?? 0.10);
  const sq = 1 - Math.abs(Math.cos(ph)) * (o.squashAmp ?? 0.025);
  const sL = Math.cos(ph) * (o.armSwingL ?? 0.18) * arm;
  const sR = -Math.cos(ph) * (o.armSwingR ?? 0.18) * arm;
  const ko = (o.kneeOut ?? 0.08) * leg;

  return {
    pos: [0, 0, 0],
    facing: 0,
    squash: sq,
    trackSpeed: stride / (stance * (1.5 / o.cycles)),
    hipOff: [sway, bob, 0],
    hipRot: [0, twist * 0.5, hipR],
    spineRot: [o.lean ?? 0.05, -twist, roll],
    headRot: [
      (o.headBob ?? 0.05) * Math.sin(ph * 2),
      (o.headYawAmp ?? 0) * Math.sin(u * TAU),
      (o.headRollAmp ?? 0) * Math.sin(ph),
    ],
    armDeltaL: [0, Math.abs(sL) * 0.22, sL],
    armDeltaR: [0, Math.abs(sR) * 0.22, sR],
    footDeltaL: [0, L.dy, L.dz],
    footDeltaR: [0, R.dy, R.dz],
    footPitchL: L.pitch,
    footPitchR: R.pitch,
    toeL: L.toe,
    toeR: R.toe,
    kneeL: [ci.hx + ko, ci.hipY * 0.65, L.dz + leg * 1.15],
    kneeR: [-ci.hx - ko, ci.hipY * 0.65, R.dz + leg * 1.15],
    tailRot: [
      (o.tailPitch ?? 0.08) * Math.sin(ph * 2),
      (o.tailYaw ?? 0.22) * Math.sin(ph),
      0,
    ],
    sec: {
      cloth: [
        [-0.04 * Math.abs(Math.sin(ph)), 0.04 * Math.sin(ph), 0.05 * Math.sin(ph)],
        [-0.07 * Math.abs(Math.sin(ph - 0.35)), 0.06 * Math.sin(ph - 0.35), 0.08 * Math.sin(ph - 0.35)],
      ],
      ear_L: [[0.06 * Math.sin(ph * 2), 0, -0.05 * Math.sin(ph * 2)]],
      ear_R: [[0.06 * Math.sin(ph * 2), 0, 0.05 * Math.sin(ph * 2)]],
    },
  };
}

/** Springy double-foot hop cycle (Tansy bunny hop, Lottie frog leap, Thistle toad plop). */
function hopPose(
  body: TownBody,
  u: number,
  opts: {
    cycles: number;
    height: number;      // in body H
    crouch: number;      // in leg
    squashMax: number;
    stretchMax: number;
    forwardLean: number;
    kickBack: number;    // in leg
    footPitchAir: number;
    armLift: number;     // in arm
    kneeSplay: number;   // in leg
    earFlop?: number;
  }
): TownPose {
  const ci = body.info;
  const leg = Math.max(0.12, ci.leg);
  const arm = Math.max(0.12, ci.arm);
  const ph = (u * opts.cycles) % 1;
  // 0..0.28 anticipation crouch; 0.28..0.86 parabolic flight; 0.86..1.0 cushioned land
  let rootY = 0;
  let crouchY = 0;
  let sq = 1;
  let pitch = 0;
  let kickZ = 0;
  let kickY = 0;
  let fPitch = 0;
  let armUp = 0;
  let ear = 0;

  if (ph < 0.28) {
    const t = ph / 0.28;
    const bell = Math.sin(t * Math.PI);
    crouchY = -opts.crouch * leg * bell;
    sq = 1 - (1 - opts.squashMax) * bell;
    pitch = opts.forwardLean * 0.7 * bell;
    armUp = -0.18 * opts.armLift * arm * bell;
    ear = -0.25 * (opts.earFlop ?? 0) * bell;
  } else if (ph < 0.86) {
    const t = (ph - 0.28) / 0.58;
    const arc = Math.sin(t * Math.PI);
    rootY = opts.height * ci.H * arc;
    // Stretch just after launch and before landing; float slightly at apex.
    const edge = Math.sin(t * Math.PI * 2);
    sq = 1 + (opts.stretchMax - 1) * (0.55 * arc + 0.25 * Math.abs(edge));
    pitch = opts.forwardLean * (0.5 - t) * 1.4;
    kickZ = -opts.kickBack * leg * arc;
    kickY = -0.12 * leg * arc;
    fPitch = opts.footPitchAir * arc;
    armUp = opts.armLift * arm * arc;
    ear = (opts.earFlop ?? 0) * (t < 0.45 ? 0.9 : -0.3) * arc;
  } else {
    const t = (ph - 0.86) / 0.14;
    const bell = Math.sin(t * Math.PI);
    crouchY = -opts.crouch * 0.85 * leg * bell;
    sq = 1 - (1 - opts.squashMax) * 0.9 * bell;
    pitch = opts.forwardLean * 0.45 * bell;
    armUp = -0.15 * opts.armLift * arm * bell;
    ear = -0.45 * (opts.earFlop ?? 0) * bell;
  }

  const ko = opts.kneeSplay * leg;
  return {
    pos: [0, rootY, 0],
    facing: 0,
    squash: sq,
    hipOff: [0, crouchY, 0],
    spineRot: [pitch, 0, 0],
    headRot: [-pitch * 0.5, 0, 0],
    armDeltaL: [0.15 * armUp, armUp, 0.45 * armUp],
    armDeltaR: [-0.15 * armUp, armUp, 0.45 * armUp],
    footDeltaL: [0, kickY, kickZ],
    footDeltaR: [0, kickY, kickZ],
    footPitchL: fPitch,
    footPitchR: fPitch,
    toeL: fPitch * 0.35,
    toeR: fPitch * 0.35,
    kneeL: [ci.hx + ko, ci.hipY * 0.65, kickZ + leg * 1.15],
    kneeR: [-ci.hx - ko, ci.hipY * 0.65, kickZ + leg * 1.15],
    tailRot: [-0.35 * Math.sin(ph * TAU), 0, 0],
    sec: {
      ear_L: [[ear, 0, 0], [ear * 1.2, 0, 0]],
      ear_R: [[ear, 0, 0], [ear * 1.2, 0, 0]],
      cape: [[Math.max(0, -pitch) + 0.18 + 0.25 * (rootY / Math.max(0.1, ci.H)), 0, 0], [0.22, 0, 0]],
      cloth: [[-0.05 - 0.10 * (rootY / Math.max(0.1, ci.H)), 0, 0], [-0.08 - 0.14 * (rootY / Math.max(0.1, ci.H)), 0, 0]],
    },
  };
}

export const CAST_MOVEMENTS: MovementSpec[] = [
  // ---- Put Ottilie (levitating owl) and Tansy (hoppy bunny) FIRST so 0-90 f test immediately checks both!
  {
    slug: "ottilie_hush",
    name: "Ottilie Hush",
    species: "Great grey owl",
    batch: 1,
    glb: "mosshollow_town/chars/ottilie_hush.glb",
    footType: "Feathered ankle + grasping talons",
    moveType: "Silent levitating glide (no footstep)",
    travelSpeed: 1.15,
    airborne: true,
    evalPose(body, u) {
      const ci = body.info;
      const ph = u * TAU;
      const hoverY = 0.34 + 0.085 * Math.sin(ph);
      const bank = 0.07 * Math.sin(ph);
      const swayX = 0.06 * Math.sin(ph);
      const leg = Math.max(0.18, ci.leg);
      const arm = Math.max(0.25, ci.arm);
      const dangle = 0.03 * Math.sin(ph - 0.6);
      return {
        pos: [swayX, hoverY, 0],
        facing: 0,
        squash: 1 + 0.025 * Math.cos(ph),
        hipOff: [0, 0, 0],
        hipRot: [0.14, 0, bank],
        spineRot: [0.18 + 0.03 * Math.cos(ph), 0.05 * Math.sin(ph), bank * 0.5],
        // Serene owl head scan: look gently left -> center -> right while hovering forward.
        headRot: [-0.14, 0.26 * Math.sin(ph), -bank * 0.8],
        // Left wing cradles the star chart steadily; right wing spreads gracefully out/back for balance.
        armDeltaL: [0.02 * arm, 0.02 * arm * Math.sin(ph), 0.01 * arm],
        armDeltaR: [-0.26 * arm, 0.18 * arm + 0.05 * arm * Math.sin(ph), -0.14 * arm],
        footDeltaL: [0, -0.02 * leg + dangle, -0.18 * leg],
        footDeltaR: [0, -0.02 * leg - dangle, -0.24 * leg],
        footPitchL: 0.68 + 0.12 * Math.sin(ph),
        footPitchR: 0.72 - 0.12 * Math.sin(ph),
        tailRot: [-0.18 + 0.08 * Math.sin(ph), 0, 0],
      };
    },
  },
  {
    slug: "Tansy",
    name: "Tansy",
    species: "Rabbit",
    batch: 0,
    glb: "mosshollow/chars/Tansy.glb",
    footType: "Long rabbit hopping feet",
    moveType: "Springy bunny hop (double-foot bound)",
    travelSpeed: 1.45,
    evalPose: (body, u) =>
      hopPose(body, u, {
        cycles: 2,
        height: 0.24,
        crouch: 0.24,
        squashMax: 0.87,
        stretchMax: 1.10,
        forwardLean: 0.22,
        kickBack: 0.42,
        footPitchAir: 0.75,
        armLift: 0.35,
        kneeSplay: 0.14,
        earFlop: 0.42,
      }),
  },
  {
    slug: "Willow",
    name: "Willow",
    species: "Otter",
    batch: 0,
    glb: "mosshollow/chars/Willow.glb",
    footType: "Webbed otter feet",
    moveType: "Bouncy otter stride",
    travelSpeed: 1.15,
    evalPose(body, u) {
      const p = walkPose(body, u, {
        cycles: 2, stride: 0.78, lift: 0.22, bob: 0.08, sway: 0.05,
        lean: 0.06, twist: 0.14, armSwingL: 0.26, armSwingR: 0.14, tailYaw: 0.26,
      });
      const ph = u * 2 * TAU;
      p.sec = {
        tail: [[0.06 * Math.sin(ph * 2), 0.24 * Math.sin(ph), 0], [0.06 * Math.cos(ph * 2), 0.28 * Math.sin(ph - 0.6), 0], [0, 0.32 * Math.sin(ph - 1.2), 0]],
        scarf: [[0.08 + 0.10 * Math.sin(ph * 2), 0, 0.05 * Math.sin(ph)], [0.12 + 0.12 * Math.cos(ph * 2), 0, 0.07 * Math.sin(ph - 0.5)]],
      };
      return p;
    },
  },
  {
    slug: "Elder_Bramble",
    name: "Elder Bramble",
    species: "Hedgehog",
    batch: 0,
    glb: "mosshollow/chars/Elder_Bramble.glb",
    footType: "Stout hedgehog paws",
    moveType: "Gentle elder cane-shuffle",
    travelSpeed: 0.52,
    camDistMul: 1.24,
    evalPose(body, u) {
      const p = walkPose(body, u, {
        cycles: 1, stride: 0.48, lift: 0.12, stance: 0.68, bob: 0.04, sway: 0.06,
        lean: 0.16, twist: 0.07, waddle: 0.04, armSwingL: 0.06, armSwingR: 0.08, headBob: 0.03,
      });
      const ph = u * TAU;
      p.sec = { shawl: [[0.04 * Math.sin(ph * 2), 0, 0], [0.06 * Math.sin(ph * 2 - 0.5), 0, 0]] };
      return p;
    },
  },
  {
    slug: "Pip",
    name: "Pip",
    species: "Moth",
    batch: 0,
    glb: "mosshollow/chars/Pip.glb",
    footType: "Airborne moth (tucked)",
    moveType: "Fluttering figure-8 hover",
    travelSpeed: 0.9,
    airborne: true,
    evalPose(body, u, rig) {
      void body;
      const ph = u * TAU;
      const hoverY = 0.34 + 0.08 * Math.sin(ph * 2);
      const swayX = 0.14 * Math.sin(ph);
      if (rig) rig.pip(u * 90, 0.55 + 0.35 * Math.sin(ph * 2));
      return {
        pos: [swayX, hoverY, 0.04 * Math.cos(ph)],
        facing: 0.22 * Math.cos(ph),
        hipOff: [0, 0, 0],
        spineRot: [0.15, 0, -0.14 * Math.cos(ph)],
      };
    },
  },

  // ---- Batch 1 remaining
  {
    slug: "nana_clover",
    name: "Nana Clover",
    species: "Badger",
    batch: 1,
    glb: "mosshollow_town/chars/nana_clover.glb",
    footType: "Badger digging claws",
    moveType: "Warm bustling baker waddle",
    travelSpeed: 0.95,
    evalPose: (body, u) =>
      walkPose(body, u, {
        cycles: 2, stride: 0.64, lift: 0.19, stance: 0.60, bob: 0.07, sway: 0.08,
        waddle: 0.08, hipRoll: 0.09, lean: 0.06, armSwingL: 0.08, armSwingR: 0.20,
        headRollAmp: -0.05, tailYaw: 0.24,
      }),
  },
  {
    slug: "barnaby",
    name: "Barnaby",
    species: "Beaver",
    batch: 1,
    glb: "mosshollow_town/chars/barnaby.glb",
    footType: "Webbed beaver paddles",
    moveType: "Heavy craftsman plod + tail sway",
    travelSpeed: 0.85,
    evalPose: (body, u) =>
      walkPose(body, u, {
        cycles: 2, stride: 0.58, lift: 0.15, stance: 0.64, bob: 0.06, sway: 0.07,
        waddle: 0.07, squashAmp: 0.045, lean: 0.05, armSwingL: 0.15, armSwingR: 0.06,
        tailYaw: 0.34, tailPitch: 0.08,
      }),
  },
  {
    slug: "rook",
    name: "Rook",
    species: "Crow",
    batch: 1,
    glb: "mosshollow_town/chars/rook.glb",
    footType: "Perching bird toes + hallux",
    moveType: "Perky crow hop-strut + alert ticks",
    travelSpeed: 1.1,
    evalPose(body, u) {
      const ci = body.info;
      const leg = Math.max(0.15, ci.leg);
      const arm = Math.max(0.20, ci.arm);
      const ph = (u * 3) % 1; // 3 crisp hops in 1.5 s
      const air = clamp((ph - 0.22) / 0.62);
      const arc = ph >= 0.22 && ph <= 0.84 ? Math.sin(air * Math.PI) : 0;
      const sq = ph < 0.22 ? 1 - 0.09 * Math.sin((ph / 0.22) * Math.PI) : ph > 0.84 ? 1 - 0.08 * Math.sin(((ph - 0.84) / 0.16) * Math.PI) : 1 + 0.06 * arc;
      // Quantized corvid head ticks!
      const tick = u < 0.30 ? -0.32 : u < 0.65 ? 0.34 : 0.0;
      return {
        pos: [0, 0.11 * ci.H * arc, 0],
        facing: 0,
        squash: sq,
        hipOff: [0, -0.10 * leg * (1 - sq), 0],
        spineRot: [0.12 - 0.16 * arc, 0, 0],
        headRot: [0.06 * Math.sin(u * 6 * Math.PI), tick, 0.08 * tick],
        armDeltaL: [0.06 * arm * arc, 0.08 * arm * arc, -0.05 * arm * arc],
        armDeltaR: [0, 0.04 * arm * arc, 0.04 * arm * arc],
        footDeltaL: [0, -0.04 * leg * arc, -0.14 * leg * arc],
        footDeltaR: [0, -0.04 * leg * arc, -0.20 * leg * arc],
        footPitchL: 0.55 * arc,
        footPitchR: 0.62 * arc,
        tailRot: [-0.28 * arc + 0.12 * Math.sin(u * 3 * TAU), 0, 0],
      };
    },
  },

  // ---- Batch 2
  {
    slug: "lottie",
    name: "Lottie Lilypad",
    species: "Frog",
    batch: 2,
    glb: "mosshollow_town/chars/lottie.glb",
    footType: "Webbed frog flippers + suction pads",
    moveType: "Joyful theatrical frog leap",
    travelSpeed: 1.35,
    evalPose(body, u) {
      const p = hopPose(body, u, {
        cycles: 2,
        height: 0.25,
        crouch: 0.28,
        squashMax: 0.86,
        stretchMax: 1.11,
        forwardLean: 0.24,
        kickBack: 0.45,
        footPitchAir: 0.85,
        armLift: 0.32,
        kneeSplay: 0.45,
      });
      // Keep teacup microphone near face while free left hand flourishes!
      const ci = body.info;
      const arm = Math.max(0.2, ci.arm);
      const ph = (u * 2) % 1;
      p.armDeltaR = [0, 0.06 * arm * Math.sin(ph * TAU), 0.04 * arm];
      p.armDeltaL = [0.22 * arm, 0.14 * arm * Math.sin(ph * Math.PI), 0.12 * arm];
      p.footYawL = 0.28;
      p.footYawR = -0.28;
      return p;
    },
  },
  {
    slug: "mossback",
    name: "Old Mossback",
    species: "Pond turtle",
    batch: 2,
    glb: "mosshollow_town/chars/mossback.glb",
    footType: "Elephantine tortoise pillar feet",
    moveType: "Ancient slow turtle plod",
    travelSpeed: 0.45,
    evalPose: (body, u) =>
      walkPose(body, u, {
        cycles: 1, stride: 0.42, lift: 0.10, stance: 0.72, bob: 0.03, sway: 0.06,
        waddle: 0.05, squashAmp: 0.03, lean: 0.08, twist: 0.06,
        armSwingL: 0.10, armSwingR: 0.06, headBob: 0.04, heelTilt: 0.08, toePoint: 0.10,
      }),
  },
  {
    slug: "thistle",
    name: "Thistle",
    species: "Toad",
    batch: 2,
    glb: "mosshollow_town/chars/thistle.glb",
    footType: "Squat semi-webbed toad feet",
    moveType: "Grumpy low toad plop-hop",
    travelSpeed: 0.85,
    evalPose(body, u) {
      const p = hopPose(body, u, {
        cycles: 2,
        height: 0.11,
        crouch: 0.22,
        squashMax: 0.84,
        stretchMax: 1.05,
        forwardLean: 0.18,
        kickBack: 0.22,
        footPitchAir: 0.55,
        armLift: 0.10,
        kneeSplay: 0.40,
      });
      const ph = (u * 2) % 1;
      const arm = Math.max(0.2, body.info.arm);
      // Keep fishing rod and tin bucket steady with subtle swing.
      p.armDeltaL = [0, 0.03 * arm * Math.sin(ph * TAU), 0.07 * arm * Math.sin(ph * TAU)];
      p.armDeltaR = [0, 0.03 * arm * Math.sin(ph * TAU), -0.04 * arm * Math.cos(ph * TAU)];
      p.headRot = [0.14, 0, 0];
      return p;
    },
  },
  {
    slug: "vesper",
    name: "Vesper",
    species: "Fire salamander",
    batch: 2,
    glb: "mosshollow_town/chars/vesper.glb",
    footType: "Splayed 4-toed amphibian feet",
    moveType: "Slinky S-wave lizard prowl",
    travelSpeed: 1.05,
    evalPose: (body, u) =>
      walkPose(body, u, {
        cycles: 2, stride: 0.72, lift: 0.18, stance: 0.58, bob: 0.04, sway: 0.07,
        lean: 0.12, twist: 0.26, hipRoll: 0.08, kneeOut: 0.24, crouch: 0.08,
        armSwingL: 0.20, armSwingR: 0.06, tailYaw: 0.42, tailPitch: 0.06,
      }),
  },

  // ---- Batch 3
  {
    slug: "ivy",
    name: "Ivy",
    species: "Duckling",
    batch: 3,
    glb: "mosshollow_town/chars/ivy.glb",
    footType: "Chunky oversized rain boots",
    moveType: "Bouncy puddle-stomp waddle",
    travelSpeed: 0.90,
    evalPose(body, u) {
      const p = walkPose(body, u, {
        cycles: 2, stride: 0.76, lift: 0.36, stance: 0.54, bob: 0.10, sway: 0.10,
        waddle: 0.14, hipRoll: 0.14, squashAmp: 0.05, armSwingL: 0.06, armSwingR: 0.06,
        headRollAmp: -0.08, tailYaw: 0.30,
      });
      // Both wings cradle the paper boat bobbing joyfully!
      const arm = Math.max(0.14, body.info.arm);
      const bob = 0.06 * arm * Math.sin(u * 4 * TAU);
      p.armDeltaL = [0, bob, 0];
      p.armDeltaR = [0, bob, 0];
      return p;
    },
  },
  {
    slug: "sorrel",
    name: "Sorrel",
    species: "Red squirrel",
    batch: 3,
    glb: "mosshollow_town/chars/sorrel.glb",
    footType: "Nimble clinging squirrel toes",
    moveType: "Hyper squirrel bound-scurry",
    travelSpeed: 1.55,
    evalPose(body, u) {
      const p = hopPose(body, u, {
        cycles: 3,
        height: 0.18,
        crouch: 0.20,
        squashMax: 0.88,
        stretchMax: 1.09,
        forwardLean: 0.24,
        kickBack: 0.36,
        footPitchAir: 0.72,
        armLift: 0.25,
        kneeSplay: 0.16,
      });
      const ph = u * 3 * TAU;
      p.tailRot = [-0.35 + 0.32 * Math.sin(ph), 0.18 * Math.cos(u * TAU), 0];
      p.headRot = [0, 0.22 * Math.sin(u * 2 * TAU), 0.08 * Math.sin(ph)];
      return p;
    },
  },
  {
    slug: "posy",
    name: "Posy",
    species: "Harvest mouse",
    batch: 3,
    glb: "mosshollow_town/chars/posy.glb",
    footType: "Petite clinging mouse toes",
    moveType: "Dainty rapid tippy-toe scurry",
    travelSpeed: 0.85,
    evalPose: (body, u) =>
      walkPose(body, u, {
        cycles: 3, stride: 0.72, lift: 0.28, stance: 0.52, bob: 0.08, sway: 0.04,
        lean: 0.10, heelTilt: -0.25, toePoint: 0.60, armSwingL: 0.24, armSwingR: 0.08,
        tailPitch: 0.18, tailYaw: 0.24,
      }),
  },
  {
    slug: "kip",
    name: "Kip",
    species: "Kingfisher",
    batch: 3,
    glb: "mosshollow_town/chars/kip.glb",
    footType: "Perching bird toes + hallux",
    moveType: "Darting low bird swoop-flight",
    travelSpeed: 1.65,
    airborne: true,
    camDistMul: 1.46,
    evalPose(body, u) {
      const ci = body.info;
      const leg = Math.max(0.14, ci.leg);
      const arm = Math.max(0.18, ci.arm);
      const ph = u * TAU;
      const flap = Math.sin(ph * 4);
      const swoop = Math.sin(ph * 2);
      return {
        pos: [0, 0.20 + 0.07 * swoop, 0],
        facing: 0,
        squash: 1 + 0.04 * swoop,
        hipOff: [0, 0, 0],
        hipRot: [0.30 - 0.08 * swoop, 0, 0],
        spineRot: [0.18, 0, 0],
        headRot: [-0.34, 0.08 * Math.sin(ph), 0],
        // Wing-arms sweep out and flap dynamically in burst flight!
        armDeltaL: [0.24 * arm, 0.16 * arm + 0.14 * arm * flap, -0.08 * arm],
        armDeltaR: [-0.12 * arm, 0.08 * arm + 0.06 * arm * flap, -0.04 * arm],
        footDeltaL: [0, 0.06 * leg, -0.28 * leg],
        footDeltaR: [0, 0.06 * leg, -0.24 * leg],
        footPitchL: 0.88,
        footPitchR: 0.84,
        tailRot: [-0.25 + 0.12 * swoop, 0, 0],
      };
    },
  },

  // ---- Batch 4
  {
    slug: "nettle",
    name: "Nettle",
    species: "Fox",
    batch: 4,
    glb: "mosshollow_town/chars/nettle.glb",
    footType: "Russet fox ankle socks + paws",
    moveType: "Clever light-footed fox trot",
    travelSpeed: 1.25,
    evalPose: (body, u) =>
      walkPose(body, u, {
        cycles: 2, stride: 0.84, lift: 0.26, stance: 0.54, bob: 0.07, sway: 0.03,
        lean: 0.12, twist: 0.15, armSwingL: 0.14, armSwingR: 0.16,
        tailYaw: 0.28, tailPitch: 0.10, headYawAmp: 0.10,
      }),
  },
  {
    slug: "odo",
    name: "Odo",
    species: "Raccoon",
    batch: 4,
    glb: "mosshollow_town/chars/odo.glb",
    footType: "Dexterous 4-toed raccoon feet",
    moveType: "Sneaky tiptoe merchant creep",
    travelSpeed: 0.80,
    evalPose(body, u) {
      const p = walkPose(body, u, {
        cycles: 2, stride: 0.62, lift: 0.30, stance: 0.60, crouch: 0.15, bob: 0.04, sway: 0.04,
        lean: 0.24, twist: 0.12, heelTilt: -0.30, toePoint: 0.55,
        armSwingL: 0.08, armSwingR: 0.03, tailYaw: 0.30,
      });
      // Shifty side glances while keeping the trinket tray level.
      p.headRot = [-0.14, 0.28 * Math.sin(u * 2 * TAU), 0];
      return p;
    },
  },
  {
    slug: "quill",
    name: "Quill",
    species: "Porcupine",
    batch: 4,
    glb: "mosshollow_town/chars/quill.glb",
    footType: "Sturdy porcupine digging claws",
    moveType: "Stiff brisk bureaucrat march",
    travelSpeed: 1.05,
    evalPose: (body, u) =>
      walkPose(body, u, {
        cycles: 2, stride: 0.68, lift: 0.34, stance: 0.56, bob: 0.03, sway: 0.01,
        lean: -0.06, twist: 0.03, armSwingL: 0.04, armSwingR: 0.22, headBob: 0.01,
        heelTilt: 0.35, toePoint: 0.20,
      }),
  },
  {
    slug: "heron",
    name: "Professor Heron",
    species: "Heron",
    batch: 4,
    glb: "mosshollow_town/chars/heron.glb",
    footType: "Long splayed wading bird toes",
    moveType: "Measured high-knee marsh stalk",
    travelSpeed: 1.15,
    evalPose(body, u) {
      const p = walkPose(body, u, {
        cycles: 1, stride: 0.68, lift: 0.38, stance: 0.60, bob: 0.03, sway: 0.02,
        lean: 0.04, twist: 0.04, armSwingL: 0.05, armSwingR: 0.08,
        toePoint: 0.65, heelTilt: 0.25,
      });
      // Signature forward-back heron neck/head bob synchronized with steps!
      p.headRot = [0.18 * Math.sin(u * 2 * TAU), 0, 0];
      return p;
    },
  },

  // ---- Batch 5
  {
    slug: "juniper",
    name: "Juniper",
    species: "Mole",
    batch: 5,
    glb: "mosshollow_town/chars/juniper.glb",
    footType: "Broad mole digging spades + claws",
    moveType: "Chugging stout mole trundle",
    travelSpeed: 0.80,
    evalPose: (body, u) =>
      walkPose(body, u, {
        cycles: 2, stride: 0.60, lift: 0.22, stance: 0.62, bob: 0.07, sway: 0.07,
        waddle: 0.07, lean: 0.14, twist: 0.12, armSwingL: 0.10, armSwingR: 0.26,
        tailYaw: 0.20,
      }),
  },
  {
    slug: "umber",
    name: "Umber",
    species: "Bat",
    batch: 5,
    glb: "mosshollow_town/chars/umber.glb",
    footType: "Petite curved nocturnal hanging claws",
    moveType: "Swooping nocturnal bat flutter",
    travelSpeed: 1.35,
    airborne: true,
    camDistMul: 1.12,
    evalPose(body, u) {
      const ci = body.info;
      const leg = Math.max(0.14, ci.leg);
      const arm = Math.max(0.18, ci.arm);
      const ph = u * TAU;
      const flap = Math.sin(ph * 3); // 3 full wingbeats per 1.5 s
      const bob = Math.cos(ph * 3);
      return {
        pos: [0, 0.24 + 0.07 * bob, 0],
        facing: 0,
        squash: 1 + 0.03 * flap,
        hipOff: [0, 0, 0],
        hipRot: [0.24, 0, 0.05 * Math.sin(ph)],
        spineRot: [0.16, 0, 0],
        headRot: [-0.24, 0.12 * Math.sin(ph), 0],
        // Flap dedicated wing_L and wing_R cloak bones!
        wingRot: {
          L: [-0.15 + 0.18 * flap, -0.35 - 0.25 * flap, 0.55 + 0.50 * flap],
          R: [-0.15 + 0.18 * flap, 0.35 + 0.25 * flap, -0.55 - 0.50 * flap],
        },
        armDeltaL: [0.08 * arm, 0.08 * arm * flap, 0.04 * arm],
        armDeltaR: [-0.04 * arm, 0.05 * arm * flap, 0.05 * arm * Math.cos(ph * 3)],
        footDeltaL: [0, -0.02 * leg, -0.22 * leg],
        footDeltaR: [0, -0.02 * leg, -0.26 * leg],
        footPitchL: 0.72,
        footPitchR: 0.76,
      };
    },
  },
  {
    slug: "wick",
    name: "Wick",
    species: "Newt",
    batch: 5,
    glb: "mosshollow_town/chars/wick.glb",
    footType: "Delicate splayed 4-toed newt feet",
    moveType: "Careful nervous tiptoe shuffle",
    travelSpeed: 0.68,
    evalPose(body, u) {
      const p = walkPose(body, u, {
        cycles: 2, stride: 0.50, lift: 0.15, stance: 0.64, bob: 0.02, sway: 0.03,
        lean: 0.16, twist: 0.05, heelTilt: -0.25, toePoint: 0.40,
        armSwingL: 0.02, armSwingR: 0.02, tailYaw: 0.18,
      });
      // Anxious glances left & right while protecting the candle tray!
      p.headRot = [0.06, 0.20 * Math.sin(u * 2 * TAU), 0.06 * Math.sin(u * 4 * TAU)];
      return p;
    },
  },
  {
    slug: "xyla",
    name: "Xyla",
    species: "Dragonfly",
    batch: 5,
    glb: "mosshollow_town/chars/xyla.glb",
    footType: "Racing ankle cuff + twin tarsal claws",
    moveType: "Hover-zip dragonfly dart (4-wing buzz)",
    travelSpeed: 1.95,
    airborne: true,
    camDistMul: 1.25,
    evalPose(body, u) {
      const ci = body.info;
      const leg = Math.max(0.14, ci.leg);
      const arm = Math.max(0.16, ci.arm);
      const ph = u * TAU;
      const zip = Math.sin(ph * 2); // 2 zip bursts in 1.5 s
      const buzzTop = Math.sin(u * 18 * TAU); // exact integer 18 cycles -> seamless loop
      const buzzBot = Math.sin(u * 18 * TAU + 1.1);
      return {
        pos: [0, 0.25 + 0.05 * Math.sin(ph * 2), 0.06 * zip],
        facing: 0,
        squash: 1,
        hipOff: [0, 0, 0],
        hipRot: [0.28 + 0.14 * zip, 0, 0],
        spineRot: [0.18 + 0.08 * zip, 0, 0],
        headRot: [-0.32 - 0.12 * zip, 0, 0],
        // Shimmering 4-wing dragonfly flutter on dedicated wing bones!
        wingRot: {
          topL: [0.10, -0.18, 0.34 * buzzTop],
          topR: [0.10, 0.18, -0.34 * buzzTop],
          botL: [-0.08, -0.14, 0.30 * buzzBot],
          botR: [-0.08, 0.14, -0.30 * buzzBot],
        },
        armDeltaL: [0, 0.04 * arm * zip, 0.06 * arm],
        armDeltaR: [0, 0.06 * arm, 0.08 * arm * zip],
        footDeltaL: [0, 0.05 * leg, -0.30 * leg],
        footDeltaR: [0, 0.05 * leg, -0.25 * leg],
        footPitchL: 0.78,
        footPitchR: 0.74,
        tailRot: [-0.18 - 0.10 * zip, 0.12 * Math.sin(ph * 2), 0],
      };
    },
  },
  {
    slug: "yarrow",
    name: "Yarrow",
    species: "Deer",
    batch: 5,
    glb: "mosshollow_town/chars/yarrow.glb",
    footType: "Cloven deer hooves + dewclaw",
    moveType: "Graceful prancing deer trot",
    travelSpeed: 1.40,
    evalPose: (body, u) =>
      walkPose(body, u, {
        cycles: 2, stride: 0.72, lift: 0.34, stance: 0.52, bob: 0.09, sway: 0.02,
        lean: -0.04, twist: 0.08, armSwingL: 0.08, armSwingR: 0.10,
        toePoint: 0.70, heelTilt: 0.20, headBob: 0.05, tailYaw: 0.18,
      }),
  },
  {
    slug: "zinnia",
    name: "Mayor Zinnia",
    species: "Goose",
    batch: 5,
    glb: "mosshollow_town/chars/zinnia.glb",
    footType: "Bright orange webbed goose flippers",
    moveType: "Pompous chest-out goose waddle",
    travelSpeed: 1.00,
    evalPose: (body, u) =>
      walkPose(body, u, {
        cycles: 2, stride: 0.62, lift: 0.22, stance: 0.60, bob: 0.05, sway: 0.08,
        waddle: 0.09, hipRoll: 0.08, lean: -0.10, twist: 0.12,
        armSwingL: 0.06, armSwingR: 0.12, headBob: 0.08, tailYaw: 0.22,
      }),
  },
];
