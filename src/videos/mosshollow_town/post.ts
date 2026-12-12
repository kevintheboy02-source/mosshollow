import { BlendFunction, BloomEffect } from "postprocessing";
/** Resolution-independent HDR bloom: MIP chain always maintains a 1920-tall reference grid so glow radius matches across
 *  0.3333 stills and 1.3333 2K final renders. Threshold 1.0 catches ONLY HDR emissives + VFX flashes. */
export const makeBloom = () => {
  const b = new BloomEffect({
    blendFunction: BlendFunction.ADD,
    intensity: 0.48,
    luminanceThreshold: 1.0,
    luminanceSmoothing: 0.08,
    mipmapBlur: true,
    levels: 5,
    radius: 0.58,
  });
  const mip = b.mipmapBlurPass;
  const origSetSize = mip.setSize.bind(mip);
  mip.setSize = (w: number, h: number) => origSetSize(Math.round((1920 * w) / Math.max(h, 1)), 1920);
  return b;
};


