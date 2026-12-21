export type Quality = 'low' | 'medium' | 'high';

// Measure sustained frame times. A single shader compile or a background tab
// must not take the renderer down a level.
export class FrameBudget {
  private previous = 0;
  private slow = 0;
  private fast = 0;
  /** A frame left out (the stage's pause at rest, a room settling): move the clock on without counting it, so the
      next sample measures only its own gap, not the pause before it. */
  skip(now: number) {
    this.previous = now;
  }
  sample(now: number, draw: number, level: Quality, idleSkips = 0): Quality {
    const dt = now - this.previous;
    this.previous = now;
    if (dt <= 0 || dt > 500) {
      this.fast = this.slow = 0;
      return level;
    }
    // At rest the stage draws every other refresh on a 60 Hz display.
    // Count that deliberate pause only in wall time, never as GPU pressure.
    const refresh = dt / (1 + idleSkips);
    this.slow = draw > 24 || refresh > 24 ? this.slow + dt : 0;
    this.fast = draw < 9 && refresh < 24 ? this.fast + dt : 0;
    if (this.slow >= 2000) {
      this.slow = 0;
      return level === 'high' ? 'medium' : 'low';
    }
    if (this.fast >= 5000) {
      this.fast = 0;
      return level === 'low' ? 'medium' : 'high';
    }
    return level;
  }
}

/** A frame drawn quickly after the stage's on-purpose pause at rest (about 32 ms between pictures): not a sign of a
    slow computer, so the budget leaves it out. A longer gap, or a slow draw, still counts. */
export function idlePause(gapMs: number, drawMs: number) {
  return gapMs > 24 && gapMs <= 45 && drawMs < 9;
}

// A busy club can alternate between a fast refresh and several missed ones.
// Count rendered frames over a window, not consecutive slow frames. Limit
// the weight of a shader compile and ignore deliberate idle refresh skips.
export class ClubBudget extends FrameBudget {
  private last?: number;
  private elapsed = 0;
  private frames = 0;
  private headroom = 0;
  private recoverAfter = 12000;
  private raised = -Infinity;
  constrained = false;

  override skip(now: number) {
    this.last = now;
    this.elapsed = this.frames = this.headroom = 0;
  }

  override sample(now: number, _draw: number, level: Quality, idleSkips = 0): Quality {
    const gap = now - (this.last ?? now);
    this.last = now;
    if (gap <= 0) return level;
    this.elapsed += Math.min(125, gap / (idleSkips + 1));
    if (++this.frames < 12 || this.elapsed < 1500) return level;
    const fps = 1000 * this.frames / this.elapsed;
    this.headroom = fps >= 55 ? this.headroom + this.elapsed : 0;
    this.elapsed = this.frames = 0;
    if (fps < 32 && level === 'low') this.constrained = true;
    if (fps < 32 && level !== 'low') {
      // Avoid cycling on machines that can only sustain the cheaper setting.
      if (now - this.raised < 5000) this.recoverAfter = Math.min(96000, this.recoverAfter * 2);
      return level === 'high' ? 'medium' : 'low';
    }
    if (level !== 'high' && this.headroom >= this.recoverAfter) {
      this.headroom = 0;
      this.raised = now;
      if (this.constrained) {
        this.constrained = false;
        return level;
      }
      return level === 'low' ? 'medium' : 'high';
    }
    return level;
  }
}
