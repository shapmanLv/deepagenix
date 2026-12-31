import React, { useEffect, useRef } from 'react';

export function Button({ children, variant = 'primary', className = '', ...props }) {
  return <button className={`button button--${variant} ${className}`} {...props}>{children}</button>;
}

export function Field({ label, id, ...props }) {
  return <label className="field" htmlFor={id}><span>{label}</span><input id={id} {...props} /></label>;
}

export function Notice({ children, kind = 'info' }) {
  return <div className={`notice notice--${kind}`} role={kind === 'error' ? 'alert' : 'status'}>{children}</div>;
}

export function LoadingState({ children }) {
  return <Notice>{children}</Notice>;
}

export function ErrorState({ children, onRetry }) {
  return <><Notice kind="error">{children}</Notice><Button onClick={onRetry}>重试</Button></>;
}

export function EmptyState({ icon, title, children }) {
  return <div className="empty-state"><span className="feature-icon" aria-hidden="true">{icon}</span><h2>{title}</h2><p>{children}</p></div>;
}

export function Dialog({ open, title, onClose, children }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);
  return <dialog ref={ref} onClose={onClose} aria-labelledby="dialog-title" className="dialog"><header><h2 id="dialog-title">{title}</h2><Button variant="quiet" onClick={onClose} aria-label="关闭">×</Button></header>{children}</dialog>;
}

export function Drawer({ open, onClose, children }) {
  const ref = useRef(null);
  useEffect(() => {
    const drawer = ref.current;
    if (open && !drawer.open) drawer.showModal();
    if (!open && drawer.open) drawer.close();
  }, [open]);
  useEffect(() => {
    if (!open) return;
    const media = window.matchMedia('(min-width: 761px)');
    const closeOnDesktop = () => { if (media.matches) onClose(); };
    media.addEventListener('change', closeOnDesktop);
    closeOnDesktop();
    return () => media.removeEventListener('change', closeOnDesktop);
  }, [open, onClose]);
  return <dialog ref={ref} className="mobile-backdrop" aria-label="主导航" onClose={onClose} onClick={event => { if (event.target === event.currentTarget) onClose(); }}><div className="mobile-drawer"><Button variant="quiet" onClick={onClose} aria-label="关闭导航">×</Button>{children}</div></dialog>;
}
