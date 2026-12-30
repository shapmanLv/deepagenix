import { chromium } from 'playwright-core';

const browser = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
try {
  await page.goto('http://localhost:8080/');
  await page.getByLabel('账号').fill('test-admin');
  await page.getByLabel('密码').fill('incorrect');
  await page.getByRole('button', { name: '登录', exact: true }).click();
  await page.getByRole('alert').waitFor();
  await page.getByLabel('密码').fill('temporary-password-123');
  await page.getByRole('button', { name: '登录', exact: true }).click();
  await page.getByRole('heading', { name: /开始探索/ }).waitFor();
  await page.screenshot({ path: '/private/tmp/deepagenix-workspace.png' });
  await page.getByRole('button', { name: /模型/, exact: false }).first().click();
  await page.getByRole('heading', { name: '模型', exact: true }).waitFor();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('button', { name: '打开导航' }).click();
  await page.getByRole('button', { name: '关闭导航' }).waitFor();
  await page.getByRole('button', { name: '关闭导航' }).click();
  await page.screenshot({ path: '/private/tmp/deepagenix-mobile.png' });
  await page.route('**/api/auth/logout', route => route.fulfill({ status: 500, body: '{}' }));
  await page.getByRole('button', { name: '打开导航' }).click();
  await page.getByRole('button', { name: '退出' }).click();
  await page.getByRole('dialog').waitFor();
  await page.keyboard.press('Escape');
  if (await page.getByRole('dialog').isVisible()) throw new Error('Dialog did not close on Escape');
  console.log('登录、错误、导航、窄屏和对话框验证通过');
} finally { await browser.close(); }
