import { Effect } from "postprocessing";
import * as THREE from "three";

/** Display grade after ACES, copied from the finished short's post.ts (the town copy of post.ts only carries the
 *  bloom). Same defaults, so town stills sit in the short's look. */
export type Grade = { exposure: number; lift: number; gamma: number; sat: number; vib: number; warm: number; contrast: number };
export const GRADE_DEFAULT: Grade = { exposure: 1.12, lift: 0.025, gamma: 1.1, sat: 1.12, vib: 0.25, warm: 0.04, contrast: 1.04 };
const GRADE_FRAG = /* glsl */ `
uniform float exposure, lift, gamma, sat, vib, warm, contrast;
void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
  vec3 c = max(inputColor.rgb, 0.0) * exposure;
  c = c + lift * (1.0 - c);
  c = pow(max(c, 0.0), vec3(1.0 / gamma));
  c = (c - 0.5) * contrast + 0.5;
  float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
  float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
  float s = sat + vib * (1.0 - clamp((mx - mn) * 2.0, 0.0, 1.0));
  c = mix(vec3(l), c, s);
  c += warm * vec3(1.0, 0.45, -0.35) * smoothstep(0.35, 0.95, l) + warm * vec3(-0.25, 0.0, 0.5) * (1.0 - smoothstep(0.0, 0.35, l));
  outputColor = vec4(clamp(c, 0.0, 1.0), inputColor.a);
}`;
export class TownGradeEffect extends Effect {
  constructor() {
    super("MHTownGrade", GRADE_FRAG, {
      uniforms: new Map(Object.entries(GRADE_DEFAULT).map(([k, v]) => [k, new THREE.Uniform(v)])),
    });
  }
  set(g: Grade) { for (const [k, v] of Object.entries(g)) this.uniforms.get(k)!.value = v; }
}
