import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const temp = await mkdtemp(join(tmpdir(), 'kb-browser-'));
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH });
const page = await browser.newPage({ viewport: { width: 1280, height: 850 } });
const cdp = await page.context().newCDPSession(page);
page.setDefaultTimeout(7000);
page.on('pageerror', console.error);
const button = name => page.getByRole('button', { name, exact: true });
const file = name => ({ name, mimeType: 'text/plain', buffer: Buffer.from('test') });
let puts = 0, active = 0, peak = 0;
page.on('request', req => {
  if (req.method() === 'PUT') {
    puts++;
    peak = Math.max(peak, ++active);
  }
});
page.on('requestfinished', req => { if (req.method() === 'PUT') active--; });

async function drag(target, paths) {
  await target.scrollIntoViewIfNeeded();
  const box = await target.boundingBox();
  for (const type of ['dragEnter', 'dragOver', 'drop']) {
    await cdp.send('Input.dispatchDragEvent', {
      type, x: box.x + 12, y: box.y + 12,
      data: { items: [], files: paths, dragOperationsMask: 1 },
    });
  }
}

async function create(label, name) {
  await button(label).click();
  await page.locator('#kb-name').fill(name);
  await button('创建').click();
  await page.locator('dialog[open]').waitFor({ state: 'hidden' });
  await page.locator('.kb select:enabled').waitFor();
}

async function screenshot(name) {
  if (process.env.KB_SCREENSHOTS) await page.screenshot({ path: join(process.env.KB_SCREENSHOTS, name + '.png') });
}

try {
  await page.goto(process.env.BASE_URL || 'http://localhost:18080/');
  await page.getByLabel('账号').fill(process.env.TEST_USERNAME || 'admin');
  await page.getByLabel('密码').fill(process.env.TEST_PASSWORD || '123');
  await button('登录').click();
  await page.locator('.sidebar').getByRole('button', { name: '知识库' }).click();
  await create('新建知识库', '项目资料 ' + Date.now());
  const first = await page.locator('.kb select').inputValue();
  await create('新建文件夹', '归档');
  const picker = page.locator('input[type=file]').first();
  await picker.setInputFiles(file('同名.txt'));
  await page.getByText('已上传 1 / 1 个文件').waitFor();
  await picker.setInputFiles([file('不应出现.txt'), file('同名.txt')]);
  await button('取消上传').click();
  assert.equal(puts, 1);
  await page.locator('.kb-path button').click();
  await page.locator('.kb-buttons button:enabled').first().waitFor();
  assert.equal(await page.getByText('不应出现.txt').count(), 0);
  await picker.setInputFiles([file('说明.txt'), file('同名.txt')]);
  await page.locator('#rename-1').fill('说明.txt');
  await button('改名并上传').click();
  await page.getByLabel('文件「说明.txt」的新名称').waitFor();
  assert.equal(puts, 1);
  await page.locator('#rename-1').fill('说明副本.txt');
  await button('改名并上传').click();
  await page.getByText('已上传 2 / 2 个文件').waitFor();
  assert.equal(puts, 3);
  const root = join(temp, '设计稿');
  await mkdir(join(root, '章节', '空目录'), { recursive: true });
  await writeFile(join(root, '章节', '正文.txt'), 'hello');
  await writeFile(join(root, '封面.txt'), Buffer.alloc(1500000));
  await drag(page.locator('.kb-drop'), [root]);
  await page.getByText('设计稿', { exact: true }).waitFor();
  await drag(page.locator('.kb-drop'), [root]);
  await page.locator('#rename-0').fill('设计稿二');
  assert.equal(puts, 5);
  await button('改名并上传').click();
  await page.getByText('设计稿二', { exact: true }).waitFor();
  await screenshot('kb-dark');
  await page.getByText('设计稿二', { exact: true }).click();
  await button('章节').click();
  await page.getByText('空目录', { exact: true }).waitFor();
  await page.getByText('正文.txt').waitFor();
  await button('展开 设计稿').click();
  await button('收起 设计稿').waitFor();
  await button('收起 设计稿二').waitFor();
  await screenshot('kb-tree');
  await button('全部收起').click();
  await button('根目录').click();
  const archive = page.locator('.kb-row').filter({ hasText: '归档' });
  await drag(archive, [join(root, '封面.txt'), join(root, '章节', '正文.txt')]);
  await page.getByText('已上传 2 / 2 个文件').waitFor();
  await button('归档').click();
  await button('正文.txt').waitFor();
  await button('封面.txt').waitFor();
  assert.equal(peak, 1);
  await page.locator('.theme-toggle').click();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator('.kb-buttons').evaluate(el => Promise.all(el.getAnimations({ subtree: true }).map(a => a.finished)));
  await screenshot('kb-light');
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await picker.setInputFiles([file('正文.txt'), file('封面.txt')]);
  await page.locator('#rename-1').waitFor();
  await screenshot('kb-modal');
  await button('取消上传').click();
  assert.equal(puts, 9);
  await create('新建知识库', '独立资料 ' + Date.now());
  await page.getByText('此目录暂时为空').waitFor();
  await page.locator('.kb select').selectOption(first);
  await page.getByText('说明副本.txt').waitFor();
  await button('说明副本.txt').click();
  await button('删除文件').click();
  await button('取消').click();
  await button('删除 说明副本.txt').click();
  await button('确认删除').click();
  await button('说明副本.txt').waitFor({ state: 'detached' });
  await button('归档').press('ArrowRight');
  await button('收起 归档').waitFor();
  await button('归档').press('ArrowLeft');
  await button('展开 归档').waitFor();
  await button('归档').click();
  await button('删除 归档').click();
  await screenshot('kb-delete');
  await button('确认删除').click();
  await page.locator('.kb-name').filter({ hasText: '归档' }).waitFor({ state: 'detached' });
  await button('删除知识库').click();
  await button('确认删除').click();
  await page.locator('dialog[open]').waitFor({ state: 'hidden' });
  assert.notEqual(await page.locator('.kb select').inputValue(), first);
  console.log('knowledge browser passed', { puts, peak });
} catch (error) {
  console.error(await page.locator('body').innerText());
  throw error;
} finally {
  await browser.close();
  await rm(temp, { recursive: true, force: true });
}
