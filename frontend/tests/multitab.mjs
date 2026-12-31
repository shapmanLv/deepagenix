import { chromium } from 'playwright-core';

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true });
const context = await browser.newContext();
const first = await context.newPage();
try {
  const url = process.env.BASE_URL || 'http://localhost:8080/';
  await first.goto(url);
  await first.getByLabel('账号').fill(process.env.TEST_USERNAME || 'csrf-test-admin');
  await first.getByLabel('密码').fill(process.env.TEST_PASSWORD || 'temporary-csrf-test-password');
  await first.getByRole('button', { name: '登录', exact: true }).click();
  await first.getByRole('heading', { name: /开始探索/ }).waitFor();
  const second = await context.newPage();
  await second.goto(url);
  await second.getByRole('heading', { name: /开始探索/ }).waitFor();
  for (const page of [first, second]) {
    await page.locator('.sidebar').getByRole('button', { name: '模型' }).click();
    await page.getByRole('button', { name: '添加连接' }).waitFor();
  }
  for (const [page, name] of [[first, 'tab-one'], [second, 'tab-two']]) {
    await page.getByRole('button', { name: '添加连接' }).click();
    await page.getByLabel('连接名称').fill(name);
    await page.getByLabel('Base URL').fill('https://example.com/v1');
    await page.getByRole('button', { name: '保存连接' }).click();
    await page.getByRole('heading', { name, exact: true }).waitFor();
  }
  for (const [page, name] of [[first, 'tab-one'], [second, 'tab-two']]) {
    const item = page.locator('article').filter({ has: page.getByRole('heading', { name, exact: true }) });
    page.once('dialog', dialog => dialog.accept());
    await item.getByRole('button', { name: '删除' }).click();
    await item.waitFor({ state: 'hidden' });
  }
  console.log('两个浏览器标签页保持独立写操作通过');
} finally {
  await browser.close();
}
