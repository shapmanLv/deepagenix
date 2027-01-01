import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Button, Dialog, Drawer, ErrorState, Field, Icon, LoadingState, Notice, ThemeToggle } from './components';
import Knowledge from './knowledge/Knowledge';
import Models from './Models';
import './styles.css';
import './visual.css';
import './light.css';

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'light' ? '#f3f5fc' : '#090d1b');
}

async function api(path, options = {}) {
  const response = await fetch(`/api${path}`, { credentials: 'same-origin', ...options });
  if (!response.ok) { const error = new Error(response.status === 401 ? '账号或密码不正确，或登录已过期。' : '服务暂时不可用，请稍后重试。'); error.status = response.status; throw error; }
  return response.json();
}

function Login({ onLogin, expired, theme, onToggleTheme }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault(); setError(''); setBusy(true);
    try { onLogin(await api('/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username, password }) })); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  return <div className="login-layout">
    <section className="login-intro">
      <Brand />
      <div className="login-story"><div className="story-label"><span /> 为想象力，创造连接</div><h1>让想法，<br /><em>拥有更多可能。</em></h1><p>在一个属于你的空间里，连接模型、组织灵感，<br className="desktop-only" />让每一个想法继续生长。</p><div className="login-signature"><span className="signature-line" /> 你的 AI 工作空间</div></div>
      <div className="login-art" aria-hidden="true"><div className="art-ring art-ring--one" /><div className="art-ring art-ring--two" /><div className="art-ring art-ring--three" /><div className="art-core"><span>✳</span></div><i className="art-star art-star--one" /><i className="art-star art-star--two" /><i className="art-star art-star--three" /></div>
      <small className="login-footer">一个空间，无限可能 <span>✦</span> DEEP AGENIX</small>
    </section>
    <main className="login-panel"><form className="login-form" onSubmit={submit}><div className="login-form-icon"><Icon name="spark" /></div><span className="login-kicker">欢迎回来</span><h2>登录工作空间</h2><p>输入管理员账号，继续你的探索。</p>{expired && <Notice>登录已过期，请重新登录。</Notice>}{error && <Notice kind="error">{error}</Notice>}<Field id="username" label="账号" name="username" placeholder="请输入账号" value={username} onChange={e => setUsername(e.target.value)} autoComplete="username" spellCheck={false} required /><Field id="password" label="密码" name="password" placeholder="请输入密码" type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" required /><Button type="submit" disabled={busy}>{busy ? '正在登录…' : '登录'} <Icon name="arrow" /></Button><div className="login-form-foot"><span>✦</span> 首次使用？请先在服务器上初始化管理员账号。</div></form><div className="login-theme"><ThemeToggle theme={theme} onToggle={onToggleTheme} /></div></main>
  </div>;
}

function Brand() { return <div className="brand"><span className="brand-mark" aria-hidden="true">✳</span><span className="brand-word">deep<span>agenix</span><small>AI WORKSPACE</small></span></div>; }

function App() {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme === 'light' ? 'light' : 'dark');
  const [session, setSession] = useState(null);
  const [state, setState] = useState('loading');
  const [expired, setExpired] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [dialog, setDialog] = useState(false);
  const [knowledgeOpened, setKnowledgeOpened] = useState(false);
  const [page, setPage] = useState('home');
  function toggleTheme() {
    const next = theme === 'dark' ? 'light' : 'dark';
    applyTheme(next);
    try { localStorage.setItem('deepagenix-theme', next); } catch { /* 当前页面仍可切换 */ }
    setTheme(next);
  }
  useEffect(() => {
    function syncTheme(event) {
      if (event.key !== 'deepagenix-theme') return;
      const next = event.newValue === 'light' ? 'light' : 'dark';
      applyTheme(next);
      setTheme(next);
    }
    window.addEventListener('storage', syncTheme);
    return () => window.removeEventListener('storage', syncTheme);
  }, []);
  async function loadSession() { setState('loading'); try { setSession(await api('/auth/me')); setState('ready'); } catch (err) { setState(err.status === 401 ? 'login' : 'error'); } }
  useEffect(() => { loadSession(); }, []);
  async function logout() { try { await api('/auth/logout', { method: 'POST', headers: { 'X-CSRF-Token': session.csrf_token } }); setSession(null); setState('login'); } catch (err) { if (err.status === 401) { setExpired(true); setState('login'); } else setDialog(true); } }
  function expireSession() { setExpired(true); setSession(null); setState('login'); }
  if (state === 'loading') return <main className="centered"><LoadingState>正在打开工作空间…</LoadingState></main>;
  if (state === 'error') return <main className="centered"><ErrorState onRetry={loadSession}>无法连接服务，请检查服务状态。</ErrorState></main>;
  if (state === 'login') return <Login theme={theme} onToggleTheme={toggleTheme} expired={expired} onLogin={value => { setExpired(false); setSession(value); setState('ready'); }} />;
  const nav = <><Brand /><div className="nav-group-label">工作空间 <span>WORKSPACE</span></div><nav aria-label="主导航"><button className={page === 'home' ? 'nav-link active' : 'nav-link'} aria-current={page === 'home' ? 'page' : undefined} onClick={() => { setPage('home'); setDrawer(false); }}><Icon name="home" /> 工作空间</button><button className={page === 'models' ? 'nav-link active' : 'nav-link'} aria-current={page === 'models' ? 'page' : undefined} onClick={() => { setPage('models'); setDrawer(false); }}><Icon name="models" /> 模型 <span className="nav-chevron" aria-hidden="true">›</span></button><button className={page === 'knowledge' ? 'nav-link active' : 'nav-link'} aria-current={page === 'knowledge' ? 'page' : undefined} onClick={() => { setKnowledgeOpened(true); setPage('knowledge'); setDrawer(false); }}><Icon name="library" /> 知识库</button></nav><div className="sidebar-bottom"><span className="avatar">{session.username.slice(0, 1).toUpperCase()}</span><span className="user-name">{session.username}<small>管理员</small></span><Button variant="quiet" onClick={logout}>退出</Button></div></>;
  return <div className="workspace"><aside className="sidebar">{nav}</aside><div className="mobile-bar"><Brand /><Button variant="quiet" onClick={() => setDrawer(true)} aria-label="打开导航">☰</Button></div><Drawer open={drawer} onClose={() => setDrawer(false)}>{nav}</Drawer><main className="workspace-main"><header className="topline"><div className="breadcrumb"><span>工作空间</span><span aria-hidden="true">/</span><strong>{page === 'home' ? '概览' : page === 'knowledge' ? '知识库' : '模型'}</strong></div><div className="topline-actions"><ThemeToggle theme={theme} onToggle={toggleTheme} /><span className="online"><i /> 工作空间已就绪</span></div></header>{page === 'home' ? <><div className="welcome"><div className="welcome-copy"><p className="welcome-label"><span>✦</span> 欢迎回来，{session.username}</p><h1>从这里，<br /><em>开始探索。</em></h1><p>连接 AI 能力，让你的想法逐渐成形。</p><button className="welcome-cta" onClick={() => setPage('models')}>开始连接模型 <Icon name="arrow" /></button></div><div className="welcome-visual" aria-hidden="true"><div className="welcome-orbit welcome-orbit--one" /><div className="welcome-orbit welcome-orbit--two" /><div className="welcome-orbit welcome-orbit--three" /><div className="welcome-core">✳</div><span className="welcome-particle welcome-particle--one" /><span className="welcome-particle welcome-particle--two" /></div></div><section className="explore"><div className="explore-heading"><div><span className="section-eyebrow">YOUR WORKSPACE</span><h2>你的工作空间</h2><p>从连接模型开始，逐步构建属于你的 AI 工作流。</p></div><span className="explore-badge">准备就绪</span></div><button className="feature-link" onClick={() => setPage('models')}><span className="feature-icon"><Icon name="models" /></span><span className="feature-copy"><strong>模型管理</strong><small>连接服务，配置并测试你的 AI 模型</small></span><span className="feature-arrow"><Icon name="arrow" /></span></button></section></> : page === 'models' ? <Models session={session} onExpired={expireSession} /> : null}{knowledgeOpened && <div hidden={page !== 'knowledge'}><Knowledge session={session} onExpired={expireSession} /></div>}</main><Dialog open={dialog} onClose={() => setDialog(false)} title="无法退出"><Notice kind="error">服务暂时不可用，请稍后重试。</Notice><Button onClick={() => setDialog(false)}>知道了</Button></Dialog></div>;
}

createRoot(document.getElementById('root')).render(<App />);
