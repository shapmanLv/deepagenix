import React, { useEffect, useId, useRef } from 'react';

const iconPaths = {
  trash: <path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7" />,
  chevron: <path d="m9 6 6 6-6 6" />,
  library: <path d="M4 4v16M9 4v16M14 5l5 15M3 17h7M14 9l4-1" />,
  folder: <path d="M3 6a2 2 0 0 1 2-2h5l3 3h6a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM3 10h18" />,
  file: <path d="M6 3h8l5 5v13H6zM14 3v6h5M9 13h7M9 17h4" />,
  upload: <path d="M12 16V3m-6 6 6-6 6 6M3 15v5h18v-5" />,
  home: <><path d="m3 10 9-7 9 7v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" /><path d="M9 21v-7h6v7" /></>,
  models: <><path d="m12 2 8.5 5v10L12 22l-8.5-5V7z" /><path d="m3.5 7 8.5 5 8.5-5M12 12v10" /></>,
  plus: <path d="M12 5v14M5 12h14" />,
  arrow: <><path d="M5 12h14M13 6l6 6-6 6" /></>,
  link: <><path d="M10 13a5 5 0 0 0 7.1 0l2.1-2.1a5 5 0 0 0-7.1-7.1l-1.2 1.2" /><path d="M14 11a5 5 0 0 0-7.1 0l-2.1 2.1a5 5 0 0 0 7.1 7.1l1.2-1.2" /></>,
  spark: <path d="m12 2 1.8 6.2L20 10l-6.2 1.8L12 18l-1.8-6.2L4 10l6.2-1.8zM19 16l.7 2.3L22 19l-2.3.7L19 22l-.7-2.3L16 19l2.3-.7z" />,
  close: <path d="M6 6l12 12M18 6 6 18" />,
  sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42" /></>,
  moon: <path d="M20.4 15.8A8.5 8.5 0 0 1 8.2 3.6 8.5 8.5 0 1 0 20.4 15.8Z" />,
};

export function Icon({ name, className = '' }) {
  return <svg className={`icon ${className}`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{iconPaths[name]}</svg>;
}

export function Button({ children, variant = 'primary', className = '', ...props }) {
  return <button className={`button button--${variant} ${className}`} {...props}>{children}</button>;
}

export function ThemeToggle({ theme, onToggle }) {
  const light = theme === 'light';
  return <button type="button" className="theme-toggle" onClick={onToggle} aria-label={light ? '切换到夜间模式' : '切换到白天模式'} aria-pressed={light} title={light ? '切换到夜间模式' : '切换到白天模式'}><span className="theme-toggle-icon"><Icon name={light ? 'sun' : 'moon'} /></span><span>{light ? '白天模式' : '夜间模式'}</span><span className="theme-toggle-switch" aria-hidden="true"><i /></span></button>;
}

export function Field({ label, id, hint, ...props }) {
  return <div className="field"><label htmlFor={id}>{label}</label><input id={id} aria-describedby={hint ? `${id}-hint` : undefined} {...props} />{hint && <small id={`${id}-hint`} className="field-hint">{hint}</small>}</div>;
}

export function Notice({ children, kind = 'info' }) {
  return <div className={`notice notice--${kind}`} role={kind === 'error' ? 'alert' : 'status'} tabIndex={kind === 'error' ? -1 : undefined}>{children}</div>;
}

export function LoadingState({ children }) {
  return <Notice>{children}</Notice>;
}

export function ErrorState({ children, onRetry }) {
  return <><Notice kind="error">{children}</Notice><Button onClick={onRetry}>重试</Button></>;
}

export function EmptyState({ icon, title, children }) {
  return <div className="empty-state"><span className="empty-orbit" aria-hidden="true"><Icon name={icon === 'link' ? 'link' : 'models'} /></span><div><h3>{title}</h3><p>{children}</p></div></div>;
}

export function FormDialog({ kicker = "模型工作空间", title, description, onClose, closeDisabled = false, error, children }) {
  const ref = useRef(null);
  const titleId = useId();
  const descriptionId = useId();
  useEffect(() => {
    const dialog = ref.current;
    const previousFocus = document.activeElement;
    dialog.showModal();
    return () => {
      if (dialog.open) dialog.close();
      if (previousFocus?.isConnected) previousFocus.focus();
    };
  }, []);
  useEffect(() => {
    if (error) ref.current?.querySelector('[role="alert"]')?.focus();
  }, [error]);
  return <dialog ref={ref} className="form-dialog" aria-labelledby={titleId} aria-describedby={descriptionId} onCancel={event => { event.preventDefault(); onClose(); }}><div className="form-dialog-header"><div><span className="form-dialog-kicker">{kicker}</span><h2 id={titleId}>{title}</h2><p id={descriptionId}>{description}</p></div><Button variant="quiet" className="icon-button" aria-label="关闭" onClick={onClose} disabled={closeDisabled}><Icon name="close" /></Button></div>{children}</dialog>;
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
