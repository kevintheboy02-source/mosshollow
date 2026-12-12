// Clip registry: every clip id 1-105 (see out/pebble/MOTION_LIBRARY.md).
import type { Clip } from "./core";
import { LOCOMOTION } from "./locomotion";
import { TRANSITIONS } from "./transitions";
import { HANDS } from "./hands";
import { REACTIONS } from "./reactions";
import { EMOTION } from "./emotion";
import { PAIRS } from "./pairs";
import { IDLES } from "./idles";
import { TOON } from "./toon";

export const CLIPS: Clip[] = [...LOCOMOTION, ...TRANSITIONS, ...HANDS, ...REACTIONS, ...EMOTION, ...PAIRS, ...IDLES, ...TOON].sort((a, b) => a.id - b.id);
export const clip = (id: number | string) => {
  const c = CLIPS.find((x) => (typeof id === "number" ? x.id === id : x.name === id));
  if (!c) throw new Error("no clip " + id);
  return c;
};
