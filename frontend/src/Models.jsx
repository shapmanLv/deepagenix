import React, { useEffect, useState } from 'react';
import { Button, EmptyState, ErrorState, Field, FormDialog, Icon, LoadingState, Notice } from './components';

const newConnection = { name: '', protocol: 'openai', base_url: '', credential: '' };
const newModel = { connection_id: '', model_name: '', display_name: '', enabled: true, capabilities: 'embedding', input_modalities: 'text', output_modalities: 'vector', embedding_dimension: '' };
const errorMessages = { address_blocked: '服务地址不在允许的网络范围内。', authentication_failed: '服务认证失败，请检查凭据。', unreachable: '无法连接服务，请检查地址和网络。', timeout: '请求超时，请稍后重试。', redirect_blocked: '服务返回了不允许的重定向。', provider_error: '服务返回了错误，请检查服务配置。', invalid_response: '服务返回的数据格式无效。', dimension_mismatch: '返回向量维度与配置不一致。', model_unavailable: '模型已停用或不支持 Embedding。', credential_unavailable: '无法读取凭据，请检查服务密钥配置。', invalid_input: '请输入有效的测试文本。' };
const splitValues = value => value.split(',').map(item => item.trim()).filter(Boolean);

export default function Models({ session, onExpired }) {
  const [connections, setConnections] = useState([]);
  const [models, setModels] = useState([]);
  const [state, setState] = useState('loading');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [connectionForm, setConnectionForm] = useState(null);
  const [modelForm, setModelForm] = useState(null);
  const [testTexts, setTestTexts] = useState({});
  const [busy, setBusy] = useState(false);

  async function request(path, options = {}) {
    const response = await fetch(`/api${path}`, { credentials: 'same-origin', ...options, headers: { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...(options.method ? { 'X-CSRF-Token': session.csrf_token } : {}), ...options.headers } });
    if (response.status === 401) { onExpired(); throw new Error('登录已过期，请重新登录。'); }
    if (!response.ok) throw new Error(response.status === 409 ? '此操作受到引用保护，请检查关联模型或业务。' : response.status === 422 ? '配置无效，请检查填写内容。' : '操作失败，请检查服务状态后重试。');
    return response.json();
  }
  async function load() {
    setState('loading'); setError('');
    try { const [nextConnections, nextModels] = await Promise.all([request('/model-connections'), request('/models')]); setConnections(nextConnections); setModels(nextModels); setState('ready'); }
    catch (err) { setError(err.message); setState('error'); }
  }
  useEffect(() => { load(); }, []);
  async function perform(action, success) {
    setBusy(true); setError(''); setNotice('');
    try { const completed = await action(); if (success && completed !== false) setNotice(success); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  async function refresh() {
    const [nextConnections, nextModels] = await Promise.all([request('/model-connections'), request('/models')]);
    setConnections(nextConnections); setModels(nextModels);
  }
  function openConnection(item = newConnection) { setError(''); setNotice(''); setConnectionForm({ ...item, credential: '' }); }
  function closeConnection() { setConnectionForm(null); setError(''); }
  function openModel(item = null) {
    setError(''); setNotice('');
    setModelForm(item ? { ...item, capabilities: item.capabilities.join(', '), input_modalities: item.input_modalities.join(', '), output_modalities: item.output_modalities.join(', '), embedding_dimension: item.embedding_dimension ?? '' } : { ...newModel, connection_id: connections[0].id });
  }
  function closeModel() { setModelForm(null); setError(''); }
  async function saveConnection(event) {
    event.preventDefault();
    await perform(async () => {
      const { id, ...values } = connectionForm;
      await request(id ? `/model-connections/${id}` : '/model-connections', { method: id ? 'PUT' : 'POST', body: JSON.stringify({ ...values, credential: values.credential || null }) });
      await refresh(); setConnectionForm(null);
    }, '连接已保存。');
  }
  async function saveModel(event) {
    event.preventDefault();
    await perform(async () => {
      const { id, ...values } = modelForm;
      const body = { ...values, capabilities: splitValues(values.capabilities), input_modalities: splitValues(values.input_modalities), output_modalities: splitValues(values.output_modalities), embedding_dimension: values.embedding_dimension === '' ? null : Number(values.embedding_dimension) };
      if (id) {
        const original = models.find(item => item.id === id);
        const fields = ['connection_id', 'model_name', 'embedding_dimension', 'capabilities', 'input_modalities', 'output_modalities'];
        const affected = (original.enabled && !body.enabled) || fields.some(field => JSON.stringify(original[field]) !== JSON.stringify(body[field]));
        if (affected) {
          const references = await request(`/models/${id}/references`);
          if (references.length && !window.confirm(`该模型被 ${references.length} 个业务引用，变更可能影响已有索引。仍要继续吗？`)) return false;
          body.confirm_impact = references.length > 0;
        }
      }
      await request(id ? `/models/${id}` : '/models', { method: id ? 'PUT' : 'POST', body: JSON.stringify(body) });
      await refresh(); setModelForm(null);
    }, '模型已保存。');
  }
  async function remove(kind, item) {
    if (!window.confirm(`确定删除“${item.name || item.display_name}”吗？`)) return;
    await perform(async () => { await request(`/${kind}/${item.id}`, { method: 'DELETE' }); await refresh(); }, '已删除。');
  }
  async function test(path, body) {
    await perform(async () => {
      const result = await request(path, { method: 'POST', ...(body ? { body: JSON.stringify(body) } : {}) });
      if (!result.ok) throw new Error(errorMessages[result.error] || '测试失败，请检查配置后重试。');
      setNotice(result.dimension ? `模型测试成功，向量维度为 ${result.dimension}。` : '连接测试成功；请另行测试具体模型。');
    });
  }

  if (state === 'loading') return <div className="model-loading"><LoadingState>正在加载模型配置…</LoadingState></div>;
  if (state === 'error') return <div className="model-loading"><ErrorState onRetry={load}>{error || '无法加载模型配置。'}</ErrorState></div>;
  const modalOpen = connectionForm || modelForm;
  return <div className="model-page">
    <header className="model-header"><div><div className="page-kicker"><Icon name="spark" /> 连接你的 AI 能力</div><h1>模型<span aria-hidden="true">管理</span></h1><p>在这里连接服务、配置模型，让 AI 能力为你的工作流所用。</p></div><div className="model-header-art" aria-hidden="true"><div className="model-header-ring" /><div className="model-header-cube"><Icon name="models" /></div><span>✦</span></div></header>
    {!modalOpen && error && <Notice kind="error">{error}</Notice>}{!modalOpen && notice && <Notice>{notice}</Notice>}
    <div className="model-overview"><div className="overview-item"><span className="overview-icon overview-icon--connection"><Icon name="link" /></span><span><small>服务连接</small><strong>{connections.length}<em>个</em></strong></span></div><div className="overview-divider" /><div className="overview-item"><span className="overview-icon overview-icon--model"><Icon name="models" /></span><span><small>已登记模型</small><strong>{models.length}<em>个</em></strong></span></div><div className="overview-note"><span>✦</span> 从一个连接开始，构建你的模型空间</div></div>
    <section className="model-section"><div className="section-heading"><div className="section-heading-copy"><span className="section-icon"><Icon name="link" /></span><div><h2>服务连接 <span className="count-badge">{connections.length}</span></h2><p>连接模型服务，安全管理访问凭据。</p></div></div><Button disabled={busy} onClick={() => openConnection()}><Icon name="plus" /> 添加连接</Button></div>
      {connections.length === 0 ? <EmptyState icon="link" title="还没有连接">添加服务连接后，即可开始配置你的第一个模型。</EmptyState> : <div className="connection-list">{connections.map(item => <article className="model-card" key={item.id}><div className="card-heading"><span className="card-symbol card-symbol--connection"><Icon name="link" /></span><div><h3>{item.name}</h3><p className="model-meta">OpenAI 兼容 <span>·</span> {item.base_url}</p><p className="credential-status"><i />{item.credential_configured ? '凭据已配置' : '未配置凭据'}</p></div></div><div className="model-actions"><Button variant="secondary" disabled={busy} onClick={() => test(`/model-connections/${item.id}/test`)}>测试连接</Button><Button variant="quiet" disabled={busy} onClick={() => openConnection(item)}>编辑</Button><Button variant="quiet" disabled={busy} onClick={() => remove('model-connections', item)}>删除</Button></div></article>)}</div>}
    </section>
    <section className="model-section"><div className="section-heading"><div className="section-heading-copy"><span className="section-icon section-icon--model"><Icon name="models" /></span><div><h2>模型目录 <span className="count-badge">{models.length}</span></h2><p>登记模型、管理能力，并测试模型是否可用。</p></div></div><Button disabled={busy || !connections.length} onClick={() => openModel()}><Icon name="plus" /> 添加模型</Button></div>
      {models.length === 0 ? <EmptyState icon="models" title="还没有模型">{connections.length ? '选择一个已创建的连接，添加你的第一个模型。' : '请先添加服务连接，再登记你的第一个模型。'}</EmptyState> : <div className="connection-list">{models.map(item => <article className="model-card" key={item.id}><div className="card-heading"><span className="card-symbol card-symbol--model"><Icon name="models" /></span><div><h3>{item.display_name}</h3> <span className={`status-pill ${item.enabled ? 'status-pill--active' : ''}`}>{item.enabled ? '已启用' : '已停用'}</span><p className="model-meta">{connections.find(connection => connection.id === item.connection_id)?.name || '未知连接'} <span>·</span> {item.model_name}</p><p className="model-meta">{item.capabilities.map(capability => `${capability}${item.callable_capabilities.includes(capability) ? '（可调用）' : '（不可调用）'}`).join('、') || '未登记能力'}{item.embedding_dimension ? ` · ${item.embedding_dimension} 维` : ''}</p></div></div><div className="model-actions"><Button variant="quiet" disabled={busy} onClick={() => openModel(item)}>编辑</Button><Button variant="quiet" disabled={busy} onClick={() => remove('models', item)}>删除</Button></div>{item.callable_capabilities.includes('embedding') && <div className="model-test"><Field id={`test-${item.id}`} label="模型测试文本" placeholder="输入一段文字，测试模型是否可用" value={testTexts[item.id] || ''} onChange={e => setTestTexts({ ...testTexts, [item.id]: e.target.value })} /><Button variant="secondary" disabled={busy || !testTexts[item.id]?.trim()} onClick={() => test(`/models/${item.id}/test`, { text: testTexts[item.id] })}>测试模型 <Icon name="arrow" /></Button></div>}</article>)}</div>}
    </section>
    {connectionForm && <FormDialog title={connectionForm.id ? '编辑连接' : '添加连接'} description="连接你的模型服务，为工作空间提供 AI 能力。" onClose={closeConnection} error={error}><form className="model-form" onSubmit={saveConnection}>{error && <Notice kind="error">{error}</Notice>}<div className="protocol-card"><span className="protocol-icon"><Icon name="link" /></span><span><strong>OpenAI 兼容</strong><small>适用于支持 OpenAI 兼容 API 的服务</small></span><span className="protocol-badge">已选协议</span></div><Field id="connection-name" label="连接名称" hint="为这个连接起一个方便识别的名称。" placeholder="例如：我的模型服务" required value={connectionForm.name} onChange={e => setConnectionForm({ ...connectionForm, name: e.target.value })} /><Field id="connection-url" label="Base URL" hint="填写服务提供商的 API 地址，通常以 /v1 结尾。" placeholder="https://api.example.com/v1" type="url" required value={connectionForm.base_url} onChange={e => setConnectionForm({ ...connectionForm, base_url: e.target.value })} /><Field id="connection-credential" label={connectionForm.id ? '替换凭据（留空保持不变）' : '访问凭据（可选）'} hint="凭据会加密保存，保存后不会再次显示。" placeholder={connectionForm.id ? '留空则继续使用现有凭据' : '输入 API Key'} type="password" autoComplete="new-password" value={connectionForm.credential} onChange={e => setConnectionForm({ ...connectionForm, credential: e.target.value })} /><div className="form-actions"><Button type="button" variant="quiet" onClick={closeConnection}>取消</Button><Button type="submit" disabled={busy}>{busy ? '正在保存…' : '保存连接'} <Icon name="arrow" /></Button></div></form></FormDialog>}
    {modelForm && <FormDialog title={modelForm.id ? '编辑模型' : '添加模型'} description="选择服务连接并填写模型信息，让它为你的工作流所用。" onClose={closeModel} error={error}><form className="model-form" onSubmit={saveModel}>{error && <Notice kind="error">{error}</Notice>}<div className="form-section-label"><span>基本信息</span><small>选择服务并填写模型标识</small></div><label className="field" htmlFor="model-connection"><span>服务连接</span><select id="model-connection" required value={modelForm.connection_id} onChange={e => setModelForm({ ...modelForm, connection_id: e.target.value })}>{connections.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><div className="form-grid"><Field id="model-name" label="服务端模型标识" hint="填写服务商提供的模型 ID。" placeholder="例如：text-embedding-3-small" required value={modelForm.model_name} onChange={e => setModelForm({ ...modelForm, model_name: e.target.value })} /><Field id="model-display" label="显示名称" hint="用于在工作空间中识别模型。" placeholder="例如：文本向量模型" required value={modelForm.display_name} onChange={e => setModelForm({ ...modelForm, display_name: e.target.value })} /></div><div className="form-section-label"><span>能力与模态</span><small>当前支持调用 Embedding 模型</small></div><Field id="model-capabilities" label="能力（逗号分隔）" hint="填写 embedding 启用向量能力；其他能力可登记但暂不可调用。" value={modelForm.capabilities} onChange={e => setModelForm({ ...modelForm, capabilities: e.target.value })} /><div className="form-grid"><Field id="model-input" label="输入模态（逗号分隔）" placeholder="text" value={modelForm.input_modalities} onChange={e => setModelForm({ ...modelForm, input_modalities: e.target.value })} /><Field id="model-output" label="输出模态（逗号分隔）" placeholder="vector" value={modelForm.output_modalities} onChange={e => setModelForm({ ...modelForm, output_modalities: e.target.value })} /></div><Field id="model-dimension" label="Embedding 维度" hint="请填写与服务商返回向量一致的正整数。" placeholder="例如：1536" type="number" min="1" step="1" value={modelForm.embedding_dimension} onChange={e => setModelForm({ ...modelForm, embedding_dimension: e.target.value })} /><label className="model-checkbox"><input type="checkbox" checked={modelForm.enabled} onChange={e => setModelForm({ ...modelForm, enabled: e.target.checked })} /><span><strong>启用模型</strong><small>启用后，模型可以被支持的功能使用。</small></span></label><div className="form-actions"><Button type="button" variant="quiet" onClick={closeModel}>取消</Button><Button type="submit" disabled={busy}>{busy ? '正在保存…' : '保存模型'} <Icon name="arrow" /></Button></div></form></FormDialog>}
  </div>;
}
