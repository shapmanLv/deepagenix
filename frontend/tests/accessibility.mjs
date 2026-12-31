import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true });
const page = await browser.newPage({ reducedMotion: 'reduce' });
try {
  await page.goto(process.env.BASE_URL || 'http://localhost:8080/');
  const username = page.getByLabel('账号');
  const password = page.getByLabel('密码');
  await username.waitFor();
  await page.keyboard.press('Tab');
  assert.equal(await username.evaluate(element => element === document.activeElement), true);
  assert.notEqual(await username.evaluate(element => getComputedStyle(element).outlineStyle), 'none');
  assert.equal(await page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches), true);
  const motionDuration = await page.evaluate(() => {
    const element = document.createElement('div');
    element.style.animationDuration = '3s';
    document.body.append(element);
    const duration = getComputedStyle(element).animationDuration;
    element.remove();
    return duration;
  });
  assert.equal(motionDuration, '1e-05s');
  await username.fill(process.env.TEST_USERNAME || 'test-admin');
  await password.fill(process.env.TEST_PASSWORD || 'temporary-password-123');
  await page.getByRole('button', { name: '登录', exact: true }).click();
  await page.getByRole('heading', { name: /开始探索/ }).waitFor();
  await page.route('**/api/auth/logout', route => route.fulfill({ status: 500, body: '{}' }));
  const logout = page.locator('.sidebar').getByRole('button', { name: '退出' });
  await logout.click();
  const dialog = page.getByRole('dialog', { name: '无法退出' });
  await dialog.waitFor();
  assert.equal(await dialog.getByRole('alert').isVisible(), true);
  assert.equal(await dialog.evaluate(element => element.contains(document.activeElement)), true);
  await page.keyboard.press('Escape');
  await dialog.waitFor({ state: 'hidden' });
  assert.equal(await logout.evaluate(element => element === document.activeElement), true);
  console.log('共享组件的标签、焦点、反馈、对话框和减少动效验证通过');
} finally {
  await browser.close();
}
