import React, { useEffect, useState } from 'react';
import { Button, FormDialog, Notice } from '../components';

const MAX_CONTENT = 4000;
const source = chunk => '原文第 ' + chunk.first_line + '–' + chunk.last_line + ' 行';

export default function ChunkDialog({ baseId, file, initialId = null, startEditing = false, api, onClose, onSaved }) {
  const [chunkId, setChunkId] = useState(initialId);
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(startEditing);
  const [draft, setDraft] = useState(null);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState('');
  const [refreshId, setRefreshId] = useState(0);
  const path = chunkId ? baseId + '/chunks/' + chunkId : baseId + '/entries/' + file.id + '/chunks?page=' + page;
  const dirty = editing && draft !== null && draft !== data?.content;

  useEffect(() => {
    let active = true;
    api(path).then(value => {
      if (active) setData(value);
    }, err => {
      if (active) setError(err);
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [api, path, refreshId]);

  useEffect(() => {
    if (!dirty) return;
    function beforeUnload(event) {
      event.preventDefault();
      event.returnValue = true;
    }
    window.addEventListener('beforeunload', beforeUnload);
    return () => window.removeEventListener('beforeunload', beforeUnload);
  }, [dirty]);

  function changeView(update) {
    setData(null);
    setDraft(null);
    setError(null);
    setNotice('');
    setEditing(false);
    setLoading(true);
    update();
  }

  function beginEdit() {
    setEditing(true);
    setDraft(data.content);
    setNotice('');
  }

  function cancelEdit() {
    setEditing(false);
    setDraft(null);
    setError(null);
    setNotice('');
  }

  function close() {
    if (working || (dirty && !window.confirm('放弃未保存的片段修改？'))) return;
    onClose();
  }

  async function save(event) {
    event.preventDefault();
    const content = (draft ?? data.content).trim();
    if (!content) {
      setError(new Error('请输入片段正文。'));
      return;
    }
    if (content === data.content) {
      cancelEdit();
      return;
    }
    setWorking(true);
    setError(null);
    setNotice('');
    try {
      const updated = await api(path, 'PUT', { content, version: data.edit_version });
      setData(updated);
      setDraft(null);
      setEditing(false);
      setNotice(updated.vector_ready ? '片段已保存，关键词和向量已更新。' : '片段已保存，关键词已更新。');
      onSaved?.(updated);
    } catch (err) { setError(err); }
    finally { setWorking(false); }
  }

  async function loadLatest() {
    setWorking(true);
    try {
      setData(await api(path));
      setError(null);
      setNotice('已载入最新版本。请核对草稿后再保存。');
    } catch (err) { setError(err); }
    finally { setWorking(false); }
  }

  return <FormDialog kicker="知识库" title={chunkId ? '片段详情' : '文件片段'} description={file.name}
    onClose={close} closeDisabled={working}>
    <div className="model-form kb-form kb-chunk-dialog">
      {loading && <p role="status">正在读取片段…</p>}
      {error && <Notice kind="error">{error.message}</Notice>}
      {!data && !loading && <Button type="button" variant="secondary"
        onClick={() => changeView(() => setRefreshId(n => n + 1))}>重新读取</Button>}
      {data && !chunkId && <>
        {data.chunks.length === 0 ? <p>此文件暂无片段。请先查看文件的索引状态。</p> :
          <ol className="kb-chunk-list">
            {data.chunks.map(chunk => <li key={chunk.id}>
              <button type="button" onClick={() => changeView(() => setChunkId(chunk.id))}>
                <strong>片段 {chunk.ordinal + 1}{chunk.heading ? ' · ' + chunk.heading : ''}</strong>
                <span>{source(chunk)}{chunk.edit_version > 0 ? ' · 已编辑' : ''}</span>
                <span className="kb-chunk-preview">{chunk.content}</span>
              </button>
            </li>)}
          </ol>}
        {(page > 1 || data.has_more) && <div className="kb-buttons">
          <Button type="button" variant="secondary" disabled={page === 1} onClick={() => changeView(() => setPage(n => n - 1))}>上一页</Button>
          <span>第 {page} 页</span>
          <Button type="button" variant="secondary" disabled={!data.has_more} onClick={() => changeView(() => setPage(n => n + 1))}>下一页</Button>
        </div>}
      </>}
      {data && chunkId && <>
        <div className="kb-chunk-meta">
          <h3>片段 {data.ordinal + 1}{data.heading ? ' · ' + data.heading : ''}</h3>
          <p>{source(data)}{data.edit_version > 0 ? ' · 已编辑' : ''}{data.vector_ready ? ' · 向量已写入' : ''}</p>
        </div>
        {notice && <Notice>{notice}</Notice>}
        {editing ? <form className="kb-chunk-edit" onSubmit={save}>
          <label htmlFor="kb-chunk-content">片段正文</label>
          <textarea id="kb-chunk-content" name="chunk-content" autoComplete="off" required maxLength={MAX_CONTENT}
            aria-describedby="kb-chunk-hint" rows={9} readOnly={working} value={draft ?? data.content}
            onChange={event => setDraft(event.target.value)} />
          <p id="kb-chunk-hint">保存后更新此片段的检索索引。原文行号仍指向上传文件。</p>
          {error?.code === 'chunk_changed' && <Button type="button" variant="secondary" onClick={loadLatest} disabled={working}>载入最新版本</Button>}
          {notice && <details><summary>查看当前已保存正文</summary><pre className="kb-chunk-content">{data.content}</pre></details>}
          <div className="form-actions">
            <Button type="button" variant="secondary" onClick={cancelEdit} disabled={working}>取消编辑</Button>
            <Button type="submit" disabled={working}>{working ? '正在保存并更新索引…' : '保存并更新索引'}</Button>
          </div>
        </form> : <>
          <pre className="kb-chunk-content">{data.content}</pre>
          <div className="form-actions">
            {!initialId && <Button type="button" variant="secondary" onClick={() => changeView(() => setChunkId(null))}>返回片段列表</Button>}
            <Button type="button" onClick={beginEdit}>编辑片段</Button>
          </div>
        </>}
      </>}
    </div>
  </FormDialog>;
}
