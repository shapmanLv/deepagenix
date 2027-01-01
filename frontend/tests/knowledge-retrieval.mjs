import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { join } from 'node:path';

const origin = new URL(process.env.BASE_URL || 'http://localhost:8082');
assert.ok(['localhost', '127.0.0.1', '[::1]'].includes(origin.hostname), 'Use a local test instance');
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH });
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
const button = name => page.getByRole('button', { name, exact: true });
const result = page.getByRole('list', { name: '召回结果' });
const errors = [];
let createdBase;
page.on('pageerror', error => errors.push(error));

async function screenshot(name) {
  if (process.env.KB_SCREENSHOTS) await page.screenshot({ path: join(process.env.KB_SCREENSHOTS, name + '.png'), fullPage: true });
}

async function query(value, mode) {
  await page.getByLabel('查询内容').fill(value);
  await page.getByLabel('检索模式').selectOption(mode);
  await page.getByLabel('返回条数').fill('5');
  const request = page.waitForResponse(response => response.url().endsWith('/search'));
  await button('开始检索').click();
  const response = await request;
  assert.equal(response.status(), 200, await response.text());
  await button('开始检索').waitFor();
}

try {
  await page.goto(origin.href);
  await page.getByLabel('账号').fill('admin');
  await page.getByLabel('密码').fill('123');
  await button('登录').click();
  await page.locator('.sidebar').getByRole('button', { name: '知识库' }).click();
  const timestamp = Date.now();
  await button('新建知识库').click();
  await page.getByLabel('知识库名称').fill('检索测试 ' + timestamp);
  await button('创建').click();
  await button('选择文件').waitFor();
  createdBase = await page.getByLabel('切换知识库').inputValue();

  await button('检索测试').click();
  await query('清蒸鲈鱼', 'hybrid');
  await page.getByText('本次显示关键词结果。', { exact: false }).waitFor();
  await page.getByText('没有找到片段。', { exact: false }).waitFor();

  await button('文件').click();
  await page.getByLabel('文件', { exact: true }).setInputFiles([
    { name: '海鲜食谱.md', mimeType: 'text/markdown', buffer: Buffer.from('# 清蒸鲈鱼\n\n放入姜片，清蒸后淋上热油。') },
    { name: '图片.png', mimeType: 'image/png', buffer: Buffer.from([137, 80, 78, 71]) },
  ]);
  await page.getByText('已上传 2 / 2 个文件').waitFor();
  await button('检索测试').click();
  for (let attempt = 0; attempt < 20; attempt++) {
    if (await page.getByText(/1 已索引.*1 不支持/).count()) break;
    const request = page.waitForResponse(response => response.url().endsWith('/index'));
    await button('刷新索引状态').click();
    const status = await (await request).json();
    if (status.keyword_counts.keyword_ready === 1 && status.keyword_counts.unsupported === 1) break;
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  await page.getByText(/1 已索引.*1 不支持/).waitFor();
  await query('鲈鱼', 'keyword');
  await result.getByRole('heading', { name: '海鲜食谱.md' }).waitFor();
  await result.getByText('查看片段').click();
  await result.getByText('放入姜片', { exact: false }).waitFor();
  await screenshot('knowledge-keyword-desktop');

  await page.setViewportSize({ width: 390, height: 844 });
  await button('切换到白天模式').click();
  await query('清蒸鲈鱼', 'hybrid');
  await result.getByRole('heading', { name: '海鲜食谱.md' }).waitFor();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
  await screenshot('knowledge-hybrid-mobile');

  await query('清蒸鲈鱼', 'vector');
  await page.getByText('知识库尚未绑定 Embedding 模型。', { exact: true }).waitFor();
  await button('删除知识库').click();
  await button('确认删除').click();
  await page.getByRole('dialog').waitFor({ state: 'hidden' });
  createdBase = null;
  assert.deepEqual(errors, []);
  console.log('Knowledge retrieval browser checks passed');
} finally {
  if (createdBase) {
    try {
      const session = await page.request.get(new URL('/api/auth/me', origin).href);
      const { csrf_token } = await session.json();
      const response = await page.request.delete(new URL('/api/knowledge/' + createdBase, origin).href, {
        headers: { Origin: origin.origin, 'X-CSRF-Token': csrf_token },
      });
      if (!response.ok()) console.error('Temporary knowledge base cleanup failed:', response.status());
    } catch (error) {
      console.error('Temporary knowledge base cleanup failed:', error.message);
    }
  }
  await browser.close();
}
