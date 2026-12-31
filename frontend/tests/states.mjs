import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true });
const page = await browser.newPage();
let release;
const pending = new Promise(resolve => { release = resolve; });
let attempts = 0;
try {
  await page.route('**/api/auth/me', async route => {
    attempts += 1;
    if (attempts === 1) {
      await pending;
      await route.fulfill({ status: 500, body: '{}' });
    } else {
      await route.continue();
    }
  });
  await page.goto(process.env.BASE_URL || 'http://localhost:8080/');
  await page.getByRole('status').getByText('正在打开工作空间…').waitFor();
  release();
  await page.getByRole('alert').getByText('无法连接服务，请检查服务状态。').waitFor();
  await page.getByRole('button', { name: '重试' }).click();
  await page.getByLabel('账号').fill(process.env.TEST_USERNAME || 'test-admin');
  await page.getByLabel('密码').fill(process.env.TEST_PASSWORD || 'temporary-password-123');
  await page.getByRole('button', { name: '登录', exact: true }).click();
  await page.route('**/api/model-connections', route => route.fulfill({ json: [] }));
  await page.route('**/api/models', route => route.fulfill({ json: [] }));
  await page.locator('.sidebar').getByRole('button', { name: '模型' }).click();
  await page.getByRole('heading', { name: '还没有模型' }).waitFor();
  assert.equal(attempts, 2);
  console.log('加载、错误重试和空状态验证通过');
} finally {
  release();
  await browser.close();
}
