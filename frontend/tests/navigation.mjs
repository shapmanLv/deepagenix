import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
try {
  await page.goto(process.env.BASE_URL || 'http://localhost:8080/');
  await page.getByLabel('账号').fill(process.env.TEST_USERNAME || 'test-admin');
  await page.getByLabel('密码').fill(process.env.TEST_PASSWORD || 'temporary-password-123');
  await page.getByRole('button', { name: '登录', exact: true }).click();
  const desktop = page.locator('.sidebar');
  await desktop.getByRole('button', { name: '模型' }).click();
  assert.equal(await desktop.getByRole('button', { name: '模型' }).getAttribute('aria-current'), 'page');
  await page.getByRole('heading', { name: '模型', exact: true }).waitFor();
  await page.setViewportSize({ width: 390, height: 844 });
  const opener = page.getByRole('button', { name: '打开导航' });
  await opener.click();
  const drawer = page.getByRole('dialog', { name: '主导航' });
  await drawer.waitFor();
  assert.equal(await drawer.getByRole('button', { name: '模型' }).getAttribute('aria-current'), 'page');
  assert.equal(await drawer.evaluate(element => element.contains(document.activeElement)), true);
  await page.keyboard.press('Escape');
  await drawer.waitFor({ state: 'hidden' });
  assert.equal(await opener.evaluate(element => element === document.activeElement), true);
  await opener.click();
  await drawer.getByRole('button', { name: '工作空间' }).click();
  await drawer.waitFor({ state: 'hidden' });
  await page.getByRole('heading', { name: /开始探索/ }).waitFor();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  await opener.click();
  await drawer.waitFor();
  await page.setViewportSize({ width: 1440, height: 900 });
  await drawer.waitFor({ state: 'hidden' });
  await desktop.getByRole('button', { name: '模型' }).click();
  await page.getByRole('heading', { name: '模型', exact: true }).waitFor();
  console.log('桌面与窄屏导航、当前位置和键盘操作验证通过');
} finally {
  await browser.close();
}
