import { useRef } from 'react';

export function RobotCredit() {
  const dialog = useRef<HTMLDialogElement>(null);
  return <>
    <button className="toggle" aria-label="About this environment" aria-haspopup="dialog"
      onClick={() => dialog.current?.showModal()}>
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden>
        <circle cx="10" cy="10" r="8" /><path d="M10 9v5M10 6v1" />
      </svg>
    </button>
    <dialog className="viewer-about" ref={dialog} aria-labelledby="viewer-about-title">
      <form method="dialog"><button className="toggle" aria-label="Close">×</button></form>
      <h2 id="viewer-about-title">About</h2>
      Reachy Mini model by <a href="/third_party/reachy-mini/NOTICE" target="_blank" rel="noopener">Pollen Robotics</a>,{' '}
      <a href="/third_party/reachy-mini/LICENSE" target="_blank" rel="noopener">licence</a>
    </dialog>
  </>;
}
