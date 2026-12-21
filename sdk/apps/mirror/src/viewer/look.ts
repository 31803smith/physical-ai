import { colours, finishes } from '../customize/finishes';
import type { Look } from '../customize/paint';
import { catalog, drawTile } from '../customize/tiles';

export type LampLook = { name: string; skin: string; color: string | null; finish: string | null; match: boolean };

export const ORIGINAL: LampLook = { name: '', skin: 'original', color: null, finish: null, match: false };

/** The shell's paint for a look, or undefined for the factory shell. */
export function paintOf(look: LampLook): Look | undefined {
  const skin = catalog.find((s) => s.id === look.skin);
  const colour = colours.find((c) => c.id === look.color);
  const finish = finishes.find((f) => f.id === look.finish);
  if (!skin && !colour && !finish) return undefined;
  return { canvas: skin && drawTile(skin), color: colour?.hex, finish: finish ?? skin ?? finishes[1] };
}

/** The ring's colour for a look: its colour, or its pattern's second colour, when it asks to match. */
export function ringOf(look: LampLook): string | undefined {
  if (!look.match) return undefined;
  return colours.find((c) => c.id === look.color)?.hex ?? catalog.find((s) => s.id === look.skin)?.colors[1];
}

/** Whether two looks paint the same (the name aside). */
export const samePaint = (a: LampLook, b: LampLook) => a.skin === b.skin && a.color === b.color && a.finish === b.finish && a.match === b.match;
