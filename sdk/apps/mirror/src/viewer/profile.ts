// The first supported robot. Model-specific code and materials stay with its profile.
import type { StageEvents } from './lamp-school/stage';
import { LiveLamp } from './lamp';

export const profile = {
  id: 'lamp',
  name: 'Lamp',
  senses: ['camera', 'sound', 'say', 'lamp', 'touch', 'feel'],
  joints: ['pitch', 'roll', 'yaw', 'shoulder', 'elbow'],
  head: 'wrist_roll',
  model: '/lamp.glb',
  skinSlots: { shell: ['Level 1'] },
  matchRing: (robot: LiveLamp, color?: string) => robot.matchRing(color),
  create: (canvas: HTMLCanvasElement, failed: (reason: string) => void, onModel?: StageEvents['onModel']) =>
    new LiveLamp(canvas, failed, onModel),
};
