// Record, as one button for the top bar beside Share and the avatar (the owner, 18 December: "Record moves to the top
// bar"): a pill like the bar's own, a red dot to start, and while it records a square, the time and a slow pulse. It
// takes what useClips gives (useclips.ts), so wherever the bar puts it, it records the room on the page:
//
//   const clips = useClips(room);
//   <RecordButton clips={clips} />
//
// Disabled until the room can be recorded, with the reason as its title (WebCodecs missing, the robot not connected).
import type { useClips } from './useclips';
import './record.css';

type Clips = Pick<ReturnType<typeof useClips>, 'ready' | 'recording' | 'seconds' | 'why' | 'record'>;

const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;

export function RecordButton({ clips, className = '' }: { clips: Clips; className?: string }) {
  const { ready, recording, seconds, why, record } = clips;
  return (
    <button type="button" className={`pg-record${recording ? ' is-recording' : ''} ${className}`} disabled={!ready && !recording}
      aria-pressed={recording} aria-label={recording ? `Stop recording, ${clock(seconds)} so far` : 'Record'}
      title={recording ? 'Stop recording' : why || 'Record'} onClick={record}>
      <span className="pg-record-mark" aria-hidden="true" />
      <span>{recording ? 'Stop' : 'Record'}</span>
      {recording && <span className="pg-record-time" aria-hidden="true">{clock(seconds)}</span>}
    </button>
  );
}
