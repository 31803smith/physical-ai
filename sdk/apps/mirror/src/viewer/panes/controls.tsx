import type { ButtonHTMLAttributes } from 'react';

export function Icon({ size, name }: { size: number; name: 'mic' | 'send' }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
    {name === 'mic' ? <><rect x="9" y="2" width="6" height="13" rx="3" /><path d="M5 10a7 7 0 0 0 14 0M12 17v5" /></>
      : <path d="M3 3l18 9-18 9 3-9zM6 12h15" />}
  </svg>;
}

type Props = ButtonHTMLAttributes<HTMLButtonElement> & { busy?: boolean; icon?: 'send'; kind?: 'plain'; small?: boolean };
export function Button({ busy, icon, kind, small, children, disabled, ...props }: Props) {
  return <button type="button" {...props} className={`button button-${kind ?? "plain"} ${small ? "button-small" : ""}`} disabled={disabled || busy} aria-busy={busy}>
    {icon && <Icon name={icon} size={small ? 17 : 20} />}{children}
  </button>;
}
