import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Button, Dialog, Field, Notice } from './components';
import './styles.css';

async function api(path, options = {}) {
  const response = await fetch(`/api${path}`, { credentials: 'same-origin', ...options });
  if (!response.ok) { const error = new Error(response.status === 401 ? '账号或密码不正确，或登录已过期。' : '服务暂时不可用，请稍后重试。'); error.status = response.status; throw error; }
  return response.json();
}

function Login({ onLogin, expired }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault(); setError(''); setBusy(true);
    try { onLogin(await api('/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username, password }) })); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  return <div className="login-layout"><section className="login-intro"><Brand /><div><div className="orbit" aria-hidden="true"><span /><span /><span /></div><h1>让想法，<br />拥有更多可能。</h1><p>在一个工作空间里，连接模型与未来的工具。</p></div><small>为你的 AI 工作流而构建</small></section><main className="login-panel"><form className="login-form" onSubmit={submit}><span className="login-kicker">欢迎回来</span><h2>登录工作空间</h2><p>使用管理员账号继续。</p>{expired && <Notice>登录已过期，请重新登录。</Notice>}{error && <Notice kind="error">{error}</Notice>}<Field id="username" label="账号" value={username} onChange={e => setUsername(e.target.value)} autoComplete="username" required /><Field id="password" label="密码" type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" required /><Button type="submit" disabled={busy}>{busy ? '正在登录…' : '登录'}</Button><small>首次使用？请先在服务器上初始化管理员账号。</small></form></main></div>;
}

function Brand() { return <div className="brand"><span className="brand-mark" aria-hidden="true">✳</span><span>deep agenix</span></div>; }

function App() {
  const [session, setSession] = useState(null);
  const [state, setState] = useState('loading');
  const [expired, setExpired] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [dialog, setDialog] = useState(false);
  const [page, setPage] = useState('home');
  async function loadSession() { setState('loading'); try { setSession(await api('/auth/me')); setState('ready'); } catch (err) { setState(err.status === 401 ? 'login' : 'error'); } }
  useEffect(() => { loadSession(); }, []);
  async function logout() { try { await api('/auth/logout', { method: 'POST', headers: { 'X-CSRF-Token': session.csrf_token } }); setSession(null); setState('login'); } catch (err) { if (err.status === 401) { setExpired(true); setState('login'); } else setDialog(true); } }
  if (state === 'loading') return <main className="centered"><Notice>正在打开工作空间…</Notice></main>;
  if (state === 'error') return <main className="centered"><Notice kind="error">无法连接服务，请检查服务状态。</Notice><Button onClick={loadSession}>重试</Button></main>;
  if (state === 'login') return <Login expired={expired} onLogin={value => { setExpired(false); setSession(value); setState('ready'); }} />;
  const nav = <><Brand /><nav aria-label="主导航"><button className={page === 'home' ? 'nav-link active' : 'nav-link'} aria-current={page === 'home' ? 'page' : undefined} onClick={() => { setPage('home'); setDrawer(false); }}><span aria-hidden="true">⌂</span> 工作空间</button><button className={page === 'models' ? 'nav-link active' : 'nav-link'} aria-current={page === 'models' ? 'page' : undefined} onClick={() => { setPage('models'); setDrawer(false); }}><span aria-hidden="true">◇</span> 模型</button></nav><div className="sidebar-bottom"><span className="avatar">{session.username.slice(0, 1).toUpperCase()}</span><span className="user-name">{session.username}<small>管理员</small></span><Button variant="quiet" onClick={logout}>退出</Button></div></>;
  return <div className="workspace"><aside className="sidebar">{nav}</aside><div className="mobile-bar"><Brand /><Button variant="quiet" onClick={() => setDrawer(true)} aria-label="打开导航">☰</Button></div>{drawer && <div className="mobile-backdrop" onClick={() => setDrawer(false)}><aside className="mobile-drawer" onClick={e => e.stopPropagation()}><Button variant="quiet" onClick={() => setDrawer(false)} aria-label="关闭导航">×</Button>{nav}</aside></div>}<main className="workspace-main"><header className="topline"><span>{page === 'home' ? '工作空间' : '模型'}</span><span className="online"><i /> 工作空间</span></header>{page === 'home' ? <><div className="welcome"><p>欢迎回来，{session.username}</p><h1>从这里，<br />开始探索。</h1><p>连接 AI 能力，让你的想法逐渐成形。</p></div><section className="explore"><div><h2>你的工作空间</h2><p>先从连接模型开始，之后可以在这里继续构建。</p></div><button className="feature-link" onClick={() => setPage('models')}><span className="feature-icon">◇</span><span><strong>模型</strong><small>连接和管理你的 AI 模型</small></span><span aria-hidden="true">↗</span></button></section></> : <section className="models-placeholder"><h1>模型</h1><p>在这里连接和管理你的 AI 模型。</p><div className="empty-state"><span className="feature-icon">◇</span><h2>模型管理即将就绪</h2><p>服务连接和模型配置将在下一阶段提供。</p></div></section>}</main><Dialog open={dialog} onClose={() => setDialog(false)} title="无法退出"><Notice kind="error">服务暂时不可用，请稍后重试。</Notice><Button onClick={() => setDialog(false)}>知道了</Button></Dialog></div>;
}

createRoot(document.getElementById('root')).render(<App />);
