import { chromium } from 'playwright-core';

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true });
const page = await browser.newPage();
try {
  await page.goto(process.env.BASE_URL || 'http://localhost:8080/');
  await page.getByLabel('账号').fill(process.env.TEST_USERNAME || 'test-admin');
  await page.getByLabel('密码').fill('incorrect');
  await page.getByRole('button', { name: '登录', exact: true }).click();
  await page.getByRole('alert').getByText('账号或密码不正确，或登录已过期。').waitFor();
  await page.getByLabel('密码').fill(process.env.TEST_PASSWORD || 'temporary-password-123');
  await page.getByRole('button', { name: '登录', exact: true }).click();
  await page.getByRole('heading', { name: /开始探索/ }).waitFor();
  await page.route('**/api/auth/logout', route => route.fulfill({ status: 401, body: '{}' }));
  await page.locator('.sidebar').getByRole('button', { name: '退出' }).click();
  await page.getByRole('status').getByText('登录已过期，请重新登录。').waitFor();
  await page.getByLabel('账号').waitFor();
  console.log('登录失败、成功和会话失效反馈验证通过');
} finally {
  await browser.close();
}
