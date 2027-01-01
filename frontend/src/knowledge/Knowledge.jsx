import React, { useCallback, useEffect, useRef, useState } from 'react';
import Retrieval from './Retrieval';
import ChunkDialog from './Chunks';
import { Button, Field, FormDialog, Icon, Notice } from '../components';
import { captureDrop, collectDroppedItems, collectSelectedFiles, manifest } from './drag';
import './knowledge.css';

const fileStates = { waiting_index: '等待索引', indexing: '索引中', keyword_ready: '关键词已索引',
  unsupported: '格式不支持', index_failed: '索引失败' };
const fileErrors = { document_too_large: '可索引的文本上限为 512 KiB。', invalid_utf8: '请将文档保存为 UTF-8 后重新上传。',
  empty_document: '文档没有可索引的文本。', file_unavailable: '无法读取原文件。', unsupported_format: '当前支持 Markdown 和 TXT。' };

function formatSize(size) {
  if (size < 1024) return size + ' B';
  const power = Math.floor(Math.log2(size) / 10);
  return (size / 1024 ** power).toFixed(1) + ' ' + ['B', 'KiB', 'MiB', 'GiB'][power];
}

function NameDialog({ dialog, close, submit, busy, error }) {
  const conflict = !!dialog.conflicts;
  const title = conflict ? '发现同名项目' : dialog.base ? '新建知识库' : '新建文件夹';
  const description = conflict
    ? '本批尚未上传。请修改以下名称，或取消整批上传后重新选择。'
    : dialog.base ? '每个知识库都有独立的文件和目录。' : '将在当前目录中创建。';
  function save(event) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    if (!conflict) return submit(data.get('name').trim());
    const items = dialog.items.map((item, i) => data.has(String(i))
      ? { ...item, name: data.get(String(i)).trim() } : item);
    submit(items);
  }
  return <FormDialog kicker="知识库" title={title} description={description} onClose={close} error={error}>
    <form className="model-form kb-form" onSubmit={save}>
      {error && <Notice kind="error">{error}</Notice>}
      {conflict ? dialog.conflicts.map(i => {
        const item = dialog.items[i];
        return <Field key={i + ':' + item.name} id={'rename-' + i} name={String(i)}
          label={(item.file ? '文件' : '文件夹') + '「' + item.name + '」的新名称'}
          defaultValue={item.name} autoComplete="off" required maxLength={255} disabled={busy} />;
      }) : <Field id="kb-name" name="name" label={dialog.base ? '知识库名称' : '文件夹名称'} autoComplete="off" required maxLength={255} disabled={busy} />}
      <div className="form-actions">
        <Button type="button" variant="secondary" onClick={close} disabled={busy}>{conflict ? '取消上传' : '取消'}</Button>
        <Button type="submit" disabled={busy}>{conflict ? '改名并上传' : '创建'}</Button>
      </div>
    </form>
  </FormDialog>;
}

export default function Knowledge({ session, onExpired }) {
  const [bases, setBases] = useState([]);
  const [trail, setTrail] = useState([]);
  const [branches, setBranches] = useState({});
  const [uploading, setUploading] = useState(false);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState('');
  const [dialog, setDialog] = useState(null);
  const [progress, setProgress] = useState('');
  const [hover, setHover] = useState(null);
  const [view, setView] = useState('files');
  const active = useRef(true);
  const files = useRef(null);
  const folder = useRef(null);
  const base = trail[0];
  const current = trail.length > 1 ? trail.at(-1).id : null;

  const api = useCallback(async (path, method = 'GET', data) => {
    const raw = data instanceof File;
    const response = await fetch(path.startsWith('/api/') ? path : '/api/knowledge/' + path, {
      method,
      headers: { 'X-CSRF-Token': session.csrf_token, 'Content-Type': raw ? 'application/octet-stream' : 'application/json' },
      body: raw ? data : JSON.stringify(data),
    });
    if (response.status === 401 && active.current) {
      active.current = false;
      onExpired();
    }
    const result = await response.json().catch(() => null);
    if (response.status === 409 && result?.conflicts) return result;
    if (result?.detail === 'pending_upload') throw new Error('还有文件等待上传，请在上传完成或预留过期后重试。');
    const chunkError = {
      chunk_changed: '片段已被其他窗口修改。载入最新版本后再保存。',
      chunk_model_changed: '知识库的模型配置已变更或不可用。检查索引设置后重试。',
      chunk_embedding_failed: '模型未能生成新向量。草稿仍在，可以重试保存。',
    }[result?.reason];
    if (chunkError) throw Object.assign(new Error(chunkError), { code: result.reason });
    if (!response.ok) throw new Error({
      404: '该项目已不存在，请刷新页面。',
      409: '名称已存在，请换一个名称。',
      413: '上传内容过大，请分批选择。',
      422: path.includes('/chunks/') ? '请输入有效的片段正文，最多 4,000 个字符。' : path.endsWith('/search') ? '请检查查询内容和返回条数。' : path.endsWith('/index')
        ? '所选 Embedding 模型不可用。' : '请检查名称和文件大小。名称不能为空或包含路径分隔符。',
    }[response.status] || '请求失败，请检查网络或重新登录。');
    return result;
  }, [session.csrf_token, onExpired]);

  async function run(action) {
    setBusy(true);
    setError('');
    try { await action(); }
    catch (err) { setError(err.message); }
    finally { setUploading(false); setBusy(false); }
  }

  async function loadBranch(library, parent = null) {
    const entries = await api(library.id + (parent ? '?parent_id=' + parent : ''));
    setBranches(previous => ({
      ...(library.id === base?.id ? previous : {}),
      [parent || library.id]: entries,
    }));
  }

  async function browse(path) {
    await loadBranch(path[0], path.length > 1 ? path.at(-1).id : null);
    setTrail(path);
  }

  function toggle(path) {
    const id = path.at(-1).id;
    if (!branches[id]) return run(async () => {
      const focused = document.activeElement;
      await loadBranch(base, id);
      if (focused?.isConnected && document.activeElement === document.body) {
        requestAnimationFrame(() => focused.focus({ preventScroll: true }));
      }
    });
    setBranches(previous => {
      const next = { ...previous };
      delete next[id];
      return next;
    });
  }

  function remove() {
    run(async () => {
      const target = dialog.remove;
      const whole = target.id === base.id;
      const result = await api(whole ? base.id : base.id + '/entries/' + target.id, 'DELETE');
      setDialog(null);
      setProgress('已删除「' + target.name + '」');
      if (result.cleanup_failed) setError('记录已删除，部分存储文件清理失败，请检查服务日志。');
      if (whole) {
        const remaining = bases.filter(item => item.id !== base.id);
        setBases(remaining);
        setBranches({});
        setTrail([]);
        if (remaining.length) await browse([remaining[0]]);
      } else {
        const parent = dialog.parent;
        setBranches(previous => {
          const next = { ...previous };
          const stack = [target.id];
          while (stack.length) {
            const id = stack.pop();
            for (const child of next[id] || []) stack.push(child.id);
            delete next[id];
          }
          const key = parent.at(-1).id;
          next[key] = next[key].filter(item => item.id !== target.id);
          return next;
        });
        if (trail.some(item => item.id === target.id)) setTrail(parent);
      }
    });
  }

  useEffect(() => {
    active.current = true;
    run(async () => {
      const list = await api('');
      setBases(list);
      if (list.length && active.current) await browse([list[0]]);
    });
    return () => { active.current = false; };
  }, []);

  useEffect(() => {
    if (!uploading) return;
    function warn(event) {
      event.preventDefault();
      event.returnValue = true;
    }
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [uploading]);

  async function prepare(items, destination, manual = false) {
    if (!active.current) return;
    const plan = await api(base.id + '/prepare', 'POST', {
      parent_id: destination,
      items: items.map(({ file, ...item }) => ({ ...item, size: file?.size })),
    });
    if (plan.conflicts) {
      if (manual) throw new Error('同名项目已存在，请换一个名称。');
      if (dialog?.conflicts) setError('还有重名项目，请换一个名称。');
      setDialog({ items, destination, conflicts: plan.conflicts });
      setProgress('');
      return;
    }
    setDialog(null);
    const queue = items.map((item, i) => ({ ...item, id: plan.ids[i] })).filter(item => item.file);
    setUploading(true);
    const failed = [];
    for (const [i, item] of queue.entries()) {
      if (!active.current) return;
      setProgress('正在上传 ' + (i + 1) + ' / ' + queue.length + ' · ' + item.name);
      const url = 'uploads/' + item.id;
      try { await api(url, 'PUT', item.file); }
      catch {
        if (!active.current) return;
        failed.push(item.name);
        await api(url, 'DELETE').catch(() => {});
      }
    }
    if (!active.current) return;
    setProgress(queue.length ? '已上传 ' + (queue.length - failed.length) + ' / ' + queue.length + ' 个文件' : '文件夹已创建');
    if (failed.length) setError('上传失败，请重新选择：' + failed.join('、'));
    await loadBranch(base, destination);
  }

  function submit(value) {
    if (busy) return;
    run(async () => {
      if (dialog.conflicts) return prepare(value, dialog.destination);
      if (!value) throw new Error('请填写名称。');
      if (!dialog.base) return prepare([{ name: value }], current, true);
      const created = await api('', 'POST', { name: value });
      setBases(list => [...list, created]);
      try { await browse([created]); }
      finally { setDialog(null); }
    });
  }

  function start(collect, destination) {
    if (busy || dialog || !base) return;
    setProgress('');
    run(async () => prepare(manifest(await collect()), destination));
  }

  function select(event) {
    const selected = Array.from(event.target.files);
    event.target.value = '';
    if (selected.length) start(() => collectSelectedFiles(selected), current);
  }

  function dropZone(id, key) {
    return {
      'data-over': hover === key,
      onDragOver(event) {
        event.preventDefault();
        event.stopPropagation();
        if (!busy && base) setHover(key);
      },
      onDragLeave(event) {
        if (!event.currentTarget.contains(event.relatedTarget)) setHover(null);
      },
      onDrop(event) {
        event.preventDefault();
        event.stopPropagation();
        setHover(null);
        start(() => collectDroppedItems(captureDrop(event.dataTransfer)), id);
      },
    };
  }

  function open(path) {
    setProgress('');
    run(() => browse(path));
  }
  function show(options) {
    setProgress('');
    setError('');
    setDialog(options);
  }
  function close() {
    if (!busy) { setDialog(null); setError(''); }
  }

  function navigateTree(event) {
    if (!event.target.matches('.kb-name') || busy) return;
    const row = event.target.closest('.kb-row');
    const arrow = row.querySelector('.kb-toggle');
    const expanded = arrow?.getAttribute('aria-expanded') === 'true';
    if (event.key === 'ArrowRight' && arrow) {
      if (expanded) row.nextElementSibling?.querySelector('.kb-name')?.focus();
      else arrow.click();
    } else if (event.key === 'ArrowLeft') {
      if (expanded) arrow.click();
      else row.closest('ul').previousElementSibling?.querySelector('.kb-name')?.focus();
    } else if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
      const names = Array.from(event.currentTarget.querySelectorAll('.kb-name'));
      names[names.indexOf(event.target) + (event.key === 'ArrowUp' ? -1 : 1)]?.focus();
    } else return;
    event.preventDefault();
  }

  function tree(path) {
    const rows = branches[path.at(-1).id];
    if (!rows) return null;
    return <ul className="kb-tree">
      {!rows.length && <li className="kb-blank">此目录暂时为空</li>}
      {rows.map(row => {
        const directory = row.size === null;
        const expanded = !!branches[row.id];
        const child = [...path, row];
        return <li key={row.id}>
          <div className="kb-row" data-selected={current === row.id}
            {...(directory ? dropZone(row.id, row.id) : {})}>
            {directory ? <button className="kb-toggle" disabled={busy} aria-expanded={expanded}
              aria-label={(expanded ? '收起 ' : '展开 ') + row.name} onClick={() => toggle(child)}>
              <Icon name="chevron" /></button> : <span className="kb-spacer" />}
            <button className="kb-name" disabled={busy} aria-current={current === row.id ? 'location' : undefined}
              onClick={() => directory ? open(child) : show({ file: row, parent: path })}>
              <Icon name={directory ? 'folder' : 'file'} /><span>{row.name}</span>
            </button>
            {directory ? current === row.id && <em>当前位置</em>
              : <><small>{formatSize(row.size)}</small><em>{fileStates[row.status] || '等待索引'}</em></>}
            <button className="kb-delete" disabled={busy} title="删除" aria-label={'删除 ' + row.name}
              onClick={() => show({ remove: row, parent: path })}><Icon name="trash" /></button>
          </div>
          {directory && expanded && tree(child)}
        </li>;
      })}
    </ul>;
  }

  const kind = dialog?.remove && (dialog.remove.id === base.id ? '知识库' : dialog.remove.size === null ? '文件夹' : '文件');
  return <section className="kb" aria-label="知识库管理" {...(view === 'files' ? dropZone(current, 'area') : {})}>
    <div className="kb-heading">
      <h1>知识库</h1>
      <Button disabled={busy} onClick={() => show({ base: true })}><Icon name="plus" />新建知识库</Button>
    </div>
    {!dialog && error && <Notice kind="error">{error}</Notice>}
    {!base && !busy && <div className="kb-empty"><Icon name="library" /><h2>创建你的第一个知识库</h2><p>按项目整理资料，保留本地文件夹的层级。</p></div>}
    {base && <>
      <div className="kb-bar">
        <select name="knowledge-base" aria-label="切换知识库" value={base.id} disabled={busy} onChange={e => open([bases.find(b => b.id === e.target.value)])}>
          {bases.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}
        </select>
        <button className="kb-delete" disabled={busy} onClick={() => show({ remove: base })}><Icon name="trash" />删除知识库</button>
      </div>
      <div className="kb-views" role="group" aria-label="知识库视图">
        <button type="button" aria-pressed={view === 'files'} onClick={() => setView('files')} disabled={busy}>文件</button>
        <button type="button" aria-pressed={view === 'retrieval'} onClick={() => setView('retrieval')} disabled={busy}>检索测试</button>
      </div>
      {view === 'retrieval' ? <Retrieval key={base.id} base={base} api={api} /> : <>
      <div className="kb-path" aria-label="当前路径">
        <span>上传到</span>
        {trail.map((entry, i) => <React.Fragment key={entry.id}>{i > 0 && <span>/</span>}
          <button disabled={busy} {...dropZone(i ? entry.id : null, 'path' + i)} onClick={() => open(trail.slice(0, i + 1))}>
            {i ? entry.name : '根目录'}
          </button></React.Fragment>)}
      </div>
      <div className="kb-drop">
        <div className="kb-buttons">
          <Button disabled={busy} onClick={() => files.current.click()}><Icon name="upload" />选择文件</Button>
          <Button disabled={busy} variant="secondary" onClick={() => folder.current.click()}>选择文件夹</Button>
          <Button variant="secondary" disabled={busy} onClick={() => show({})}>新建文件夹</Button>
        </div>
        <p>拖入文件或文件夹，保留目录结构。也可直接拖到树中的文件夹。</p>
        <input hidden aria-label="文件" ref={files} type="file" multiple onChange={select} />
        <input hidden aria-label="文件夹" ref={folder} type="file" webkitdirectory="" multiple onChange={select} />
      </div>
      <div className="kb-info"><strong>文件树</strong><span role="status">{progress || (busy ? '正在处理…' : '单文件最大 1 GiB')}</span>
        <button disabled={busy} onClick={() => run(async () => {
          await Promise.all(Object.keys(branches).map(key => loadBranch(base, key === base.id ? null : key)));
        })}>刷新文件状态</button>
        <button disabled={busy} onClick={() => { setBranches({ [base.id]: branches[base.id] }); setTrail([base]); }}>全部收起</button>
      </div>
      <div className="kb-list" onKeyDown={navigateTree}>{tree([base])}</div>
      </>}
    </>}
    {dialog?.remove ? <FormDialog kicker="确认删除" title={'删除' + kind + '？'} onClose={close} error={error}
      description={'将永久删除「' + [...(dialog.parent || []), dialog.remove].map(item => item.name).join(' / ') + '」' + (kind === '文件' ? '' : '及其中所有文件和子目录') + '，同时清除相关索引任务。此操作无法撤销。'}>
      <div className="model-form kb-form">
        {error && <Notice kind="error">{error}</Notice>}
        <div className="form-actions"><Button variant="secondary" disabled={busy} onClick={close}>取消</Button>
          <Button variant="danger" className="kb-confirm" disabled={busy} onClick={remove}>{busy ? '删除中…' : '确认删除'}</Button></div>
      </div>
    </FormDialog> : dialog?.file ? <FormDialog kicker="文件详情" title={dialog.file.name} onClose={close}
      description={dialog.parent.map(item => item.name).join(' / ')}>
      <div className="model-form kb-form"><p>{formatSize(dialog.file.size)} · {fileStates[dialog.file.status] || '等待索引'}
        {dialog.file.vector_status === 'vector_ready' && ' · 向量已索引'}
        {dialog.file.vector_status === 'vector_failed' && ' · 向量索引失败'}</p>
        {fileErrors[dialog.file.error] && <p>{fileErrors[dialog.file.error]}</p>}
        <div className="form-actions">
          <Button variant="secondary" onClick={close}>返回</Button>
          <Button onClick={() => show({ chunkFile: dialog.file })}>查看片段</Button>
          <Button variant="danger" className="kb-confirm" onClick={() => show({ remove: dialog.file, parent: dialog.parent })}>删除文件</Button>
        </div>
      </div>
    </FormDialog> : dialog?.chunkFile ? <ChunkDialog baseId={base.id} file={dialog.chunkFile} api={api} onClose={close} />
      : dialog && <NameDialog dialog={dialog} error={error} busy={busy} submit={submit} close={close} />}
  </section>;
}
