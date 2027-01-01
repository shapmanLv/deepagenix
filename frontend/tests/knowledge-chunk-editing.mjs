import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { join } from 'node:path';
import { chromium } from 'playwright-core';

const origin = new URL(process.env.BASE_URL || 'http://localhost:8082');
assert.ok(['localhost', '127.0.0.1', '[::1]'].includes(origin.hostname));
const modelId = process.env.KB_TEST_MODEL_ID;
const database = process.env.KB_TEST_DATABASE_CONTAINER;
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH });
const page = await browser.newPage({ baseURL: origin.href, viewport: { width: 1300, height: 900 } });
const button = name => page.getByRole('button', { name, exact: true });
const modal = page.getByRole('dialog');
const headers = { Origin: origin.origin };
const errors = [];
page.on('pageerror', error => errors.push(error));
let base;

async function request(method, url, data, expected = 200) {
  const response = await page.request.fetch('/api/' + url, { method, headers, data });
  assert.equal(response.status(), expected, await response.text());
  return response.json();
}

function snapshot(fileId) {
  assert.match(fileId, /^[a-f0-9-]{36}$/);
  const sql = "SELECT json_agg(row_to_json(t) ORDER BY ordinal) FROM (" +
    "SELECT c.id, c.ordinal, c.xmin::text AS chunk_row, v.xmin::text AS vector_row, " +
    "md5(v.embedding::text) AS vector_hash, c.keywords::text, c.edit_version " +
    "FROM knowledge_chunks c LEFT JOIN knowledge_vectors v ON v.chunk_id=c.id WHERE c.file_id = '" +
    fileId + "') t";
  return JSON.parse(execFileSync('docker', [
    'exec', database, 'psql', '-U', 'deepagenix', '-d', 'deepagenix', '-Atc', sql,
  ], { encoding: 'utf8' }));
}

async function screenshot(name) {
  if (process.env.KB_SCREENSHOTS) await page.screenshot({ path: join(process.env.KB_SCREENSHOTS, name + '.png') });
}

async function query(text, mode) {
  await page.getByLabel('查询内容').fill(text);
  await page.getByLabel('检索模式').selectOption(mode);
  const response = page.waitForResponse(res => res.url().endsWith('/search'));
  await button('开始检索').click();
  const result = await response;
  assert.equal(result.status(), 200, await result.text());
  await button('开始检索').waitFor();
  return result.json();
}

try {
  await page.goto('/');
  await page.getByLabel('账号').fill('admin');
  await page.getByLabel('密码').fill('123');
  await button('登录').click();
  await page.locator('.sidebar').getByRole('button', { name: '知识库' }).waitFor();
  headers['X-CSRF-Token'] = (await request('GET', 'auth/me')).csrf_token;
  base = await request('POST', 'knowledge/', { name: '片段编辑验收 ' + Date.now() });
  const path = 'knowledge/' + base.id;
  if (modelId) await request('PUT', path + '/index', { model_id: modelId });

  const original = Buffer.from('# 主菜\n\nquartzalpha 红烧茄子。\n\n## 配菜\n\nnectarbeta 清蒸鲈鱼。');
  const { ids: [fileId] } = await request('POST', path + '/prepare', {
    items: [{ name: '两道菜.md', size: original.length }],
  });
  await request('PUT', 'knowledge/uploads/' + fileId, original);
  for (let attempt = 0; attempt < 80; attempt++) {
    const state = await request('GET', path + '/index');
    assert.equal(state.vector_counts.vector_failed || 0, 0, JSON.stringify(state));
    if (state.keyword_counts.keyword_ready && (!modelId || state.vector_counts.vector_ready)) break;
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  const chunkPath = path + '/entries/' + fileId + '/chunks';
  const before = (await request('GET', chunkPath)).chunks;
  assert.equal(before.length, 2);
  if (modelId) assert.ok(before.every(chunk => chunk.vector_ready));
  const rowsBefore = database ? snapshot(fileId) : null;

  await page.locator('.sidebar').getByRole('button', { name: '知识库' }).click();
  await page.getByLabel('切换知识库').selectOption(base.id);
  await button('两道菜.md').click();
  await modal.getByRole('button', { name: '查看片段', exact: true }).click();
  await modal.getByRole('button', { name: /片段 1/ }).click();
  await modal.getByText('quartzalpha 红烧茄子。', { exact: false }).waitFor();
  await modal.getByRole('button', { name: '编辑片段', exact: true }).click();
  await page.getByLabel('片段正文').fill('# 主菜\n\norbitdelta 西红柿鸡蛋汤。');
  await screenshot('chunk-editor-desktop');
  await button('保存并更新索引').click();
  await modal.getByText(modelId ? '片段已保存，关键词和向量已更新。' : '片段已保存，关键词已更新。').waitFor();

  const after = (await request('GET', chunkPath)).chunks;
  assert.equal(after[0].edit_version, before[0].edit_version + 1);
  assert.equal(after[0].first_line, before[0].first_line);
  assert.equal(after[0].last_line, before[0].last_line);
  assert.deepEqual(after[1], before[1]);
  if (rowsBefore) {
    const rowsAfter = snapshot(fileId);
    assert.deepEqual(rowsAfter[1], rowsBefore[1]);
    assert.notEqual(rowsAfter[0].keywords, rowsBefore[0].keywords);
    if (modelId) assert.notEqual(rowsAfter[0].vector_hash, rowsBefore[0].vector_hash);
  }
  const conflict = await request('PUT', path + '/chunks/' + before[0].id, {
    content: '过期草稿', version: before[0].edit_version,
  }, 409);
  assert.equal(conflict.reason, 'chunk_changed');

  await button('关闭').click();
  await button('检索测试').click();
  assert.equal((await query('quartzalpha', 'keyword')).results.length, 0);
  const updated = await query('orbitdelta', 'keyword');
  assert.equal(updated.results[0].id, after[0].id);
  if (modelId) {
    const semantic = await query('番茄鸡蛋汤怎么做', 'vector');
    assert.equal(semantic.results[0].id, after[0].id);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await query('orbitdelta', 'keyword');
  await page.getByText('查看片段', { exact: true }).click();
  await button('编辑片段').click();
  await page.getByLabel('片段正文').waitFor();
  assert.match(await page.getByLabel('片段正文').inputValue(), /orbitdelta/);
  assert.ok(await modal.evaluate(dialog => dialog.scrollWidth <= dialog.clientWidth));
  await screenshot('chunk-editor-mobile');
  await button('关闭').click();
  assert.deepEqual(errors, []);
  console.log('Chunk edit, single-row reindex, version conflict and desktop/mobile checks passed');
} finally {
  try { if (base) await request('DELETE', 'knowledge/' + base.id); }
  finally { await browser.close(); }
}
