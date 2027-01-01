import React, { useEffect, useRef, useState } from 'react';
import { Button, Notice } from '../components';
import ChunkDialog from './Chunks';

const modelStates = {
  unconfigured: '尚未绑定 Embedding 模型，关键词检索可以使用。',
  unavailable: '当前模型不可用。启用模型或选择其他模型。',
  changed: '当前模型配置已变更，请重建向量。',
};
const vectorWarnings = {
  model_unconfigured: '知识库尚未绑定 Embedding 模型。',
  model_unavailable: 'Embedding 模型不可用。',
  model_changed: '模型配置已变更，请重建向量。',
  vectors_not_ready: '当前没有可检索的向量，请查看索引状态。',
  dimension_mismatch: '模型返回的向量维度与系统配置不一致。',
  timeout: 'Embedding 服务响应超时。',
  authentication_failed: 'Embedding 服务鉴权失败，请检查模型连接。',
};
const amount = (counts, ...states) => states.reduce((total, state) => total + (counts[state] || 0), 0);
const formatScore = score => score.toFixed(4);

function IndexSettings({ path, api, status, refresh, onChanged }) {
  const [models, setModels] = useState([]);
  const [chosen, setChosen] = useState(status.model_id || '');
  const [working, setWorking] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState('');

  useEffect(() => {
    let active = true;
    api('/api/models?callable_embedding=true').then(
      rows => { if (active) setModels(rows.filter(row => row.embedding_dimension <= 16000)); },
      err => { if (active) setError(err.message); },
    );
    return () => { active = false; };
  }, [api]);

  async function save(rebuild) {
    setError('');
    setSaved('');
    setWorking(true);
    try {
      await api(path, 'PUT', { model_id: chosen || null, rebuild });
      onChanged();
      await refresh();
      setSaved(chosen ? '已安排向量索引任务。' : '已取消绑定。');
    } catch (err) { setError(err.message); }
    finally { setWorking(false); }
  }

  const missing = chosen && !models.some(model => model.id === chosen);
  return <form className="kb-index-form" onSubmit={event => { event.preventDefault(); save(false); }}>
      <label>Embedding 模型
        <select name="embedding-model" value={chosen} disabled={working} onChange={event => setChosen(event.target.value)}>
          <option value="">未选择</option>
          {missing && <option value={chosen} disabled>当前模型暂不可选</option>}
          {models.map(model => <option value={model.id} key={model.id}>{model.display_name}（{model.embedding_dimension} 维）</option>)}
        </select>
      </label>
      <div className="kb-buttons">
        <Button type="submit" disabled={working || !!missing || chosen === (status.model_id || '')}>保存模型</Button>
        <Button type="button" variant="secondary" disabled={working || !chosen || !!missing || chosen !== status.model_id}
          onClick={() => save(true)}>重建向量</Button>
      </div>
      <p>切换模型或重建时，关键词检索仍可使用。文档片段和查询会发送到所选模型服务。</p>
      {error && <Notice kind="error">{error}</Notice>}
      <p role="status">{working ? '正在保存…' : saved}</p>
    </form>;
}

export default function Retrieval({ base, api }) {
  const [status, setStatus] = useState(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [mode, setMode] = useState('hybrid');
  const [result, setResult] = useState(null);
  const [searching, setSearching] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [statusError, setStatusError] = useState('');
  const [searchError, setSearchError] = useState('');
  const [editingHit, setEditingHit] = useState(null);
  const searchVersion = useRef(0);
  const path = base.id + '/index';

  useEffect(() => {
    let active = true;
    api(path).then(
      data => { if (active) setStatus(data); },
      err => { if (active) setStatusError(err.message); },
    );
    return () => { active = false; };
  }, [api, path]);

  async function refresh() {
    setRefreshing(true);
    setStatusError('');
    try { setStatus(await api(path)); }
    catch (err) { setStatusError(err.message); }
    finally { setRefreshing(false); }
  }

  async function search(event) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const query = values.get('query').trim();
    if (!query) {
      setSearchError('请输入要查找的内容。');
      event.currentTarget.elements.query.focus();
      return;
    }
    const version = ++searchVersion.current;
    setSearching(true);
    setResult(null);
    setSearchError('');
    try {
      const data = await api(base.id + '/search', 'POST', { query, mode, limit: Number(values.get('limit')) });
      if (version === searchVersion.current) setResult(data);
    } catch (err) {
      if (version === searchVersion.current) setSearchError(err.message);
    }
    finally { setSearching(false); }
  }

  function onChunkSaved(updated) {
    searchVersion.current++;
    setResult(previous => previous && ({ ...previous, edited: true, results: previous.results.map(hit =>
      hit.id === updated.id ? { ...hit, content: updated.content, edited: true } : hit) }));
  }

  return <section className="kb-retrieval" aria-label="检索测试">
    <div className="kb-retrieval-status">
      <div aria-live="polite">
        {status ? <>
          <p><strong>关键词</strong> {amount(status.keyword_counts, 'keyword_ready')} 已索引 · {amount(status.keyword_counts, 'waiting_index', 'indexing')} 处理中
            · {amount(status.keyword_counts, 'index_failed')} 失败 · {amount(status.keyword_counts, 'unsupported')} 不支持</p>
          <p><strong>向量</strong> {amount(status.vector_counts, 'vector_ready')} 已构建 · {status.model_id ? amount(status.vector_counts, 'waiting_vector', 'vector_indexing') : 0} 处理中
            · {amount(status.vector_counts, 'vector_failed')} 失败</p>
          {modelStates[status.model_state] && <p>{modelStates[status.model_state]}</p>}
        </> : !statusError && <p>正在获取索引状态…</p>}
        {statusError && <Notice kind="error">{statusError}</Notice>}
      </div>
      <Button type="button" variant="secondary" disabled={refreshing} onClick={refresh}>{refreshing ? '刷新中…' : '刷新索引状态'}</Button>
    </div>
    {status && <details className="kb-index-settings" onToggle={event => setSettingsOpen(event.currentTarget.open)}>
      <summary>索引设置</summary>
      {settingsOpen && <IndexSettings path={path} api={api} status={status} refresh={refresh} onChanged={() => {
        searchVersion.current++;
        setResult(null);
        setSearchError('');
      }} />}
    </details>}
    <form className="kb-search-form" onSubmit={search}>
      <label className="kb-query">查询内容
        <input name="query" required maxLength={500} autoComplete="off" placeholder="输入菜名或描述，例如「番茄炒蛋」…" />
      </label>
      <label>检索模式
        <select name="mode" value={mode} onChange={event => setMode(event.target.value)} disabled={searching}>
          <option value="hybrid">混合</option>
          <option value="keyword">关键词</option>
          <option value="vector">向量</option>
        </select>
      </label>
      <label>返回条数
        <input name="limit" type="number" inputMode="numeric" min={1} max={20} defaultValue={10} required />
      </label>
      <Button type="submit" disabled={searching}>{searching ? '检索中…' : '开始检索'}</Button>
    </form>
    {searchError && <Notice kind="error">{searchError}</Notice>}
    <div role="status" className="kb-result-status">
      {searching && '正在检索…'}
      {result?.edited && <p>有片段已更新。再次检索可查看新排名。</p>}
      {result?.warning && <p>{vectorWarnings[result.warning] || '本次查询未能获取向量结果。'}
        {result.mode === 'hybrid' && '本次显示关键词结果。'}</p>}
      {result && (result.results.length ? <p>返回 {result.results.length} 个片段</p>
        : <p>{result.mode === 'vector' && result.warning ? '请检查模型和索引状态后再试。' : '没有找到片段。可换个关键词，或查看索引状态。'}</p>)}
    </div>
    {result?.results.length > 0 && <ol className="kb-results" aria-label="召回结果">
      {result.results.map(hit => <li className="kb-result" key={hit.id}>
        <h3>{hit.path.join(' / ')}</h3>
        <p>{hit.heading && <>{hit.heading} · </>}第 {hit.first_line}–{hit.last_line} 行</p>
        {!hit.edited && <div className="kb-result-scores">
          {hit.keyword && <span>关键词 #{hit.keyword.rank} · {formatScore(hit.keyword.score)}</span>}
          {hit.vector && <span>向量 #{hit.vector.rank} · {formatScore(hit.vector.score)}</span>}
          {result.mode === 'hybrid' && <span>融合分 {formatScore(hit.score)}</span>}
        </div>}
        <details>
          <summary>查看片段</summary>
          <p className="kb-result-content">{hit.content}</p>
          <Button type="button" variant="secondary" onClick={() => setEditingHit(hit)}>编辑片段</Button>
        </details>
      </li>)}
    </ol>}
    {editingHit && <ChunkDialog baseId={base.id} file={{ name: editingHit.path.join(' / ') }} initialId={editingHit.id}
      startEditing api={api} onClose={() => setEditingHit(null)} onSaved={onChunkSaved} />}
  </section>;
}
